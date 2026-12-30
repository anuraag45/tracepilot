from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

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


def zip_body(files):
    body = BytesIO()
    with ZipFile(body, "w", ZIP_DEFLATED) as archive:
        for name, content in files.items():
            member = ZipInfo(name)
            # Keep the ZIP member exactly as provided, including literal backslashes on Windows.
            member.filename = name
            archive.writestr(member, content, compress_type=ZIP_DEFLATED)
    return body.getvalue()


METRICS = "time,api_cpu,db_cpu\n10,1,2\n11,2,3\n12,9,5\n13,10,6\n"


def upload(client, body, **headers):
    return client.post("/cases", content=body, headers={"Content-Type": "application/zip", **headers})


def test_routing_errors_use_the_documented_error_shape(client):
    missing = client.get("/nope")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found" and missing.json()["error"]["request_id"]
    wrong = client.delete("/cases")
    assert wrong.status_code == 405 and wrong.json()["error"]["code"] == "method_not_allowed"
    assert wrong.headers["allow"] and wrong.headers["x-request-id"]


@pytest.mark.parametrize("files,code", [
    ({}, "archive_expansion_limit"),
    ({"../evil/data.csv": METRICS, "inject_time.txt": "12"}, "unsafe_archive_path"),
    ({"/etc/data.csv": METRICS, "inject_time.txt": "12"}, "unsafe_archive_path"),
    ({"a\\data.csv": METRICS, "inject_time.txt": "12"}, "unsafe_archive_path"),
    ({"data.csv": METRICS, "inject_time.txt": "12", "run.sh": "x"}, "unexpected_archive_entry"),
    ({"data.csv": METRICS, "inject_time.txt": "abc"}, "invalid_injection_timestamp"),
    ({"data.csv": METRICS, "inject_time.txt": "100"}, "invalid_metric_timestamps"),
    ({"data.csv": "time,a\n", "inject_time.txt": "12"}, "invalid_metrics_shape"),
    ({"data.csv": "time,a\n" + "1,1\n" * 20001, "inject_time.txt": "12"}, "invalid_metrics_shape"),
    ({"data.csv": "time,a,b\n10,1,2\n11,x,3\n12,2,5\n13,1,1\n", "inject_time.txt": "12"}, "invalid_archive"),
    ({"metrics.parquet": b"PAR1junkPAR1", "inject_time.txt": "12"}, "invalid_archive"),
    ({f"d/f{i}.txt": "x" for i in range(21)}, "archive_expansion_limit"),
    ({"data.csv": "time,a,b\n10,1,2\n11,2,3\n12,9,5\n13,10,6\n" + "0" * 130_000_000,
      "inject_time.txt": "12"}, "archive_expansion_limit"),
])
def test_malformed_and_hostile_archives_are_rejected(client, files, code):
    response = upload(client, zip_body(files))
    assert response.status_code == 422 and response.json()["error"]["code"] == code
    assert all(case["source"] == "benchmark" for case in client.get("/cases").json())


def test_oversized_uploads_are_rejected_with_and_without_content_length(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD", 1024)
    assert upload(client, b"\0" * 2048).json()["error"]["code"] == "upload_too_large"
    chunked = upload(client, iter([b"\0" * 600, b"\0" * 600]))
    assert chunked.status_code == 413 and chunked.json()["error"]["code"] == "upload_too_large"
    assert not list(main.STORAGE.glob("*"))


def test_case_name_is_validated_and_never_rendered_as_html(client):
    body = zip_body({"data.csv": METRICS, "inject_time.txt": "12"})
    assert upload(client, body, **{"X-Case-Name": "x" * 101}).json()["error"]["code"] == "invalid_case_name"
    assert upload(client, body, **{"X-Case-Name": "a\tb"}).json()["error"]["code"] == "invalid_case_name"
    name = "<script>alert(1)</script>"
    case = upload(client, body, **{"X-Case-Name": name}).json()
    job = client.post(f"/cases/{case['id']}/investigate").json()["id"]
    html = client.get(f"/investigations/{job}/report?format=html").text
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<script>" not in client.get(f"/investigations/{job}/report").text


def test_unrankable_upload_reports_a_specific_failure_code(client):
    flat = zip_body({"data.csv": "time,a,b\n10,1,2\n11,1,2\n12,1,2\n13,1,2\n", "inject_time.txt": "12"})
    case = upload(client, flat).json()
    job = client.post(f"/cases/{case['id']}/investigate").json()["id"]
    result = client.get(f"/investigations/{job}").json()
    assert result["state"] == "failed" and result["fallback"] == "no_rankable_metrics"
    assert client.get(f"/investigations/{job}/report").status_code == 404


def test_unexpected_worker_error_uses_generic_failure_code(client, monkeypatch):
    def explode(*args):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(worker, "snapshot", explode)
    case = upload(client, zip_body({"data.csv": METRICS, "inject_time.txt": "12"})).json()
    job = client.post(f"/cases/{case['id']}/investigate").json()["id"]
    result = client.get(f"/investigations/{job}").json()
    assert result["state"] == "failed" and result["fallback"] == "investigation_failed"


def test_job_timeout_callback_marks_investigation_failed(client):
    case = client.get("/cases").json()[0]
    with main.Session.begin() as db:
        db.add(main.Investigation(id="11111111-1111-1111-1111-111111111111", case_id=case["id"], state="running"))

    class Job:
        args = ("11111111-1111-1111-1111-111111111111",)

    worker.mark_failed(Job, None, None, None, None)
    result = client.get("/investigations/11111111-1111-1111-1111-111111111111").json()
    assert result["state"] == "failed" and result["fallback"] == "investigation_failed"


def test_write_rate_limit_returns_429_and_reads_stay_available(client, monkeypatch):
    class Counting(LocalRedis):
        count = 0

        def eval(self, *args):
            Counting.count += 1
            return Counting.count

    monkeypatch.setattr(main, "redis", Counting())
    codes = [client.post("/cases", content=b"x", headers={"Content-Type": "application/zip"}).status_code
             for _ in range(22)]
    assert codes[:20] == [422] * 20 and codes[20:] == [429, 429]
    limited = client.post("/cases", content=b"x")
    assert limited.headers["retry-after"] == "60" and limited.json()["error"]["code"] == "rate_limited"
    assert client.get("/cases").status_code == 200


def test_redis_outage_returns_503_for_writes(client, monkeypatch):
    from redis.exceptions import ConnectionError as RedisDown

    class Down(LocalRedis):
        def eval(self, *args):
            raise RedisDown("down")

        def ping(self):
            raise RedisDown("down")

    monkeypatch.setattr(main, "redis", Down())
    write = client.post("/cases", content=b"x", headers={"Content-Type": "application/zip"})
    assert write.status_code == 503 and write.json()["error"]["code"] == "queue_unavailable"
    assert client.get("/health").status_code == 503
    assert client.get("/cases").status_code == 200


def test_foreign_origin_is_rejected_before_any_work(client):
    denied = client.post("/cases", content=b"x", headers={"Origin": "http://evil.example",
                                                         "Content-Type": "application/zip"})
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "origin_not_allowed"
    preflight = client.options("/cases", headers={"Origin": "http://evil.example",
                                                  "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in preflight.headers


@pytest.mark.parametrize("value", ["abc", "", "0", "-3", "1.5", "5000"])
def test_invalid_upload_limit_fails_fast_with_a_clear_message(value):
    from app.api.config import upload_limit

    with pytest.raises(RuntimeError, match="TRACEPILOT_UPLOAD_MB"):
        upload_limit(value)
    assert upload_limit("25") == 25 * 1024 * 1024


def test_web_explains_every_upload_error_code():
    import re
    from pathlib import Path

    sources = "".join(Path(name).read_text(encoding="utf-8") for name in ("app/api/archive.py", "app/api/main.py"))
    codes = set(re.findall(r'(?:InvalidArchive|HTTPException)\((?:\d+, )?"([a-z_]+)"', sources))
    codes |= {"invalid_logs_schema", "invalid_traces_schema", "rate_limited"}
    codes -= {"case_not_found", "investigation_not_found", "report_not_ready"}
    client_ts = Path("app/web/src/app/client.ts").read_text(encoding="utf-8")
    labelled = set(re.findall(r"^\s+([a-z_]+): \"", client_ts, flags=re.M))
    assert codes <= labelled, sorted(codes - labelled)


@pytest.mark.parametrize("value", ["Gemini", "gemni", " gemini"])
def test_unrecognised_llm_provider_is_logged_and_falls_back(monkeypatch, caplog, value):
    monkeypatch.setenv("LLM_PROVIDER", value)
    with caplog.at_level("WARNING", logger="tracepilot.worker"):
        assert worker.provider() == "none"
    assert "LLM_PROVIDER" in caplog.text


@pytest.mark.parametrize("value", ["none", "gemini"])
def test_recognised_llm_provider_is_silent(monkeypatch, caplog, value):
    monkeypatch.setenv("LLM_PROVIDER", value)
    with caplog.at_level("WARNING", logger="tracepilot.worker"):
        assert worker.provider() == value
    assert not caplog.text
