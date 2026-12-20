from research.fusion import fuse


def test_rule_based_fusion_uses_positive_multisource_signals_and_preserves_candidates():
    packages = [
        {"service": "gateway", "evidence": [{"kind": "metric", "anomaly_score": 10}]},
        {"service": "cache", "evidence": [{"kind": "logs", "error_count_delta": 8},
                                         {"kind": "traces", "error_rate_delta": 0.3}]},
        {"service": "worker", "evidence": [{"kind": "logs", "error_count_delta": -2}]},
    ]
    assert fuse(packages) == ["cache", "gateway", "worker"]


def test_rule_based_fusion_preserves_baseline_when_evidence_is_missing():
    packages = [{"service": "z", "evidence": []}, {"service": "a", "evidence": []}]
    assert fuse(packages) == ["z", "a"]
