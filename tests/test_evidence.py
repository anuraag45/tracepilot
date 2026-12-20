import json

import pandas as pd

from research.evidence import compact_json, make_packages


def test_evidence_uses_stable_ids_and_joins_parent_spans():
    injection = 1_700_000_000
    times = [injection - 2, injection - 1, injection, injection + 1]
    metrics = pd.DataFrame({"time": times, "gateway_cpu": [1, 1, 5, 6],
                            "gateway_memory": [2, 2, 4, 4]})
    logs = pd.DataFrame({"timestamp": times[2:], "container_name": ["gateway", "gateway"],
                         "message": ["ERROR user@example.test \x01", "ERROR user@example.test"]})
    traces = pd.DataFrame([
        ["trace1", "parent", None, "gateway", (injection - 1) * 1_000_000, 2000, 0],
        ["trace2", "parent", None, "gateway", injection * 1_000_000, 4000, 1],
        ["trace2", "child", "parent", "cache", injection * 1_000_000, 1000, 0],
    ], columns=["traceID", "spanID", "parentSpanID", "serviceName", "startTime",
                "duration", "statusCode"])
    metric_only = make_packages(["gateway"], metrics, injection)[0]
    multi = make_packages(["gateway"], metrics, injection, logs=logs, traces=traces)[0]
    by_kind = {item["kind"]: item for item in multi["evidence"] if item["kind"] != "metric"}
    assert by_kind["logs"]["error_count_delta"] == 2
    assert by_kind["logs"]["error_templates"] == ["ERROR <value>"]
    assert by_kind["traces"]["downstream"] == ["cache"]
    assert by_kind["traces"]["median_latency_delta_ms"] == 2
    assert [item for item in multi["evidence"] if item["kind"] == "metric"] == metric_only["evidence"]


def test_candidate_limit_applies_to_serialized_bytes():
    metrics = pd.DataFrame({"time": [1, 2], "gateway_cpu": [1, 2]})
    package = make_packages(["gateway"], metrics, 2, byte_cap=48)[0]
    raw = compact_json(package)
    assert len(raw) <= 48
    assert json.loads(raw) == {"service": "gateway", "evidence": []}
