from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import main, seed
from app.api.db import Base
from app.worker import main as worker


class LocalQueue:
    def __init__(self, *args, **kwargs):
        pass

    def enqueue(self, function, identifier, **kwargs):
        function(identifier)


class LocalRedis:
    def ping(self):
        return True

    def eval(self, *args):
        return 1


@pytest.fixture()
def client(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(engine, expire_on_commit=False)
    for module in (main, seed, worker):
        monkeypatch.setattr(module, "Session", db)
    monkeypatch.setattr(seed, "DEMO", True)
    monkeypatch.setattr(main, "STORAGE", tmp_path)
    monkeypatch.setattr(worker, "STORAGE", tmp_path)
    monkeypatch.setattr(main, "Queue", LocalQueue)
    monkeypatch.setattr(main, "redis", LocalRedis())
    monkeypatch.setenv("LLM_PROVIDER", "none")
    seed.seed()
    with TestClient(main.app) as test:
        yield test
    engine.dispose()


def test_replay_completes_and_report_is_linked(client):
    response = client.get("/health")
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]
    case = client.get("/cases").json()[0]
    job = client.post(f"/cases/{case['id']}/investigate")
    assert job.status_code == 202
    endpoint = f"/investigations/{job.json()['id']}"
    result = client.get(endpoint).json()
    assert result["state"] == "completed"
    assert result["ranking"] and result["evidence"]
    assert result["report_ready"]
    assert "# TracePilot incident report" in client.get(endpoint + "/report").text
    assert "<dt id=" in client.get(endpoint + "/report?format=html").text


def test_uploaded_case_and_error_shape(client):
    denied = client.post("/cases", content=b"invalid")
    assert denied.status_code == 415 and "request_id" in denied.json()["error"]
    body = BytesIO()
    with ZipFile(body, "w") as archive:
        archive.writestr("inject_time.txt", "12")
        archive.writestr("data.csv", "time,api_cpu,db_cpu\n10,1,2\n11,2,3\n12,9,5\n13,10,6\n")
    accepted = client.post("/cases", content=body.getvalue(), headers={"Content-Type": "application/zip"})
    assert accepted.status_code == 201
    assert accepted.json()["modality"] == ["metrics"]
    job = client.post(f"/cases/{accepted.json()['id']}/investigate").json()
    result = client.get(f"/investigations/{job['id']}").json()
    assert result["state"] == "completed" and result["topology"] == []


def test_benchmark_publishes_only_measured_results(client):
    result = client.get("/benchmark/results").json()
    assert result["dev_baselines"]["b0"] == "baro"
    assert result["dev_deterministic"]["complete"]
    if "test_ablations" in result:
        assert result["test_ablations"]["complete"]
