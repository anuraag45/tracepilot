from argparse import Namespace
import hashlib
import json
import subprocess

import pandas as pd
import pytest

from research import experiments
from research.gemini import Generation, ProviderError


def test_score_fusion_and_cache_identity():
    assert experiments.score_fusion(["a", "b", "c"], {"a": 100, "b": 25, "c": 0},
                                    ["b", "a", "c"]) == ["a", "b", "c"]
    key = experiments.response_key("run-1", 42, "M3", [])
    assert key != experiments.response_key("run-2", 42, "M3", [])
    assert key != experiments.response_key("run-1", 137, "M3", [])


def test_live_dev_checkpoint_resumes_and_fusion_uses_same_response(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    (data / "splits.json").write_text(json.dumps({"dev": ["case"], "test": ["holdout"]}))
    pd.DataFrame([{"case": "case", "root_cause_service": "a", "system": "ob", "fault": "cpu",
                   "dataset": "RE2-OB", "inject_time": 12, "has_logs": False,
                   "has_traces": False}]).to_parquet(data / "cases.parquet")
    experiments.write_json(tmp_path / "results/dev_deterministic.json",
                           {"complete": True, "count": 1, "methods": {"B0": {}, "B1": {}}})
    monkeypatch.setattr(experiments, "check_smoke", lambda *args: "fixture-binding")
    monkeypatch.setattr(experiments, "incident", lambda *args, **kwargs: (None, None, None))
    monkeypatch.setattr(experiments, "baro_shortlist", lambda *args: (["a", "b"], {"a": 2, "b": 1}))
    monkeypatch.setattr(experiments, "make_packages", lambda *args, **kwargs: [
        {"service": service, "evidence": [{"id": f"E-{service}-1"}]} for service in ("a", "b")
    ])

    class FixtureClient:
        calls = []
        pause = True

        def __init__(self, *args, **kwargs):
            pass

        def generate(self, packages, *, seed, prompt):
            if self.pause and self.calls:
                raise ProviderError("local_daily_quota")
            self.calls.append((seed, prompt))
            text = json.dumps({"ranking": [
                {"service": service, "confidence": 1, "reason": "fixture",
                 "evidence_refs": [f"E-{service}-1"]} for service in ("a", "b")
            ]})
            return Generation(text, 10, 5, 1, "fixture")

        def usage(self):
            return {"generation_requests": len(self.calls)}

    monkeypatch.setattr(experiments, "Gemini", FixtureClient)
    args = Namespace(data=data, mode="gemini", final=False, run_id="dev-fixture", freeze=False)
    assert experiments.experiment(args) == 3
    FixtureClient.pause = False
    assert experiments.experiment(args) == 0
    assert len(FixtureClient.calls) == len(experiments.ABLATIONS) * 3
    assert len({seed for seed, prompt in FixtureClient.calls}) == 3
    rows = json.loads((tmp_path / "results/dev_live_rows.json").read_text())
    for variant in experiments.ABLATIONS:
        assert len(rows[variant]) == len(rows[variant + "_fusion"]) == 3
        assert [row["response_key"] for row in rows[variant]] == [
            row["response_key"] for row in rows[variant + "_fusion"]
        ]
        assert len({row["response_key"] for row in rows[variant]}) == 3


def test_heldout_freeze_must_be_committed_and_match_dev_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "research/frozen_config.json"
    report = tmp_path / "results/dev_ablations.json"
    experiments.write_json(report, {"complete": True})
    freeze = {"source": "source", "model": experiments.MODEL, "method": "M3_fusion",
              "seed": experiments.PROTOCOL["heldout_seed"],
              "dev_report_sha256": hashlib.sha256(report.read_bytes()).hexdigest()}
    experiments.write_json(path, freeze)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 1, b"", b""))
    with pytest.raises(ValueError, match="Commit the exact frozen"):
        experiments.load_freeze("source")
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 0, path.read_bytes(), b""))
    assert experiments.load_freeze("source") == freeze
    experiments.write_json(report, {"complete": True, "changed": True})
    with pytest.raises(ValueError, match="does not match"):
        experiments.load_freeze("source")
