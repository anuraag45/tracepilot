import json

from research.ranking import validate_response

BASELINE = ["gateway", "cache"]
EVIDENCE = {"gateway": {"E-gateway-1"}, "cache": {"E-cache-1"}}


def response():
    return {"ranking": [
        {"service": "cache", "confidence": 0.7, "evidence_refs": ["E-cache-1"], "reason": "Spike"},
        {"service": "gateway", "confidence": 0.3, "evidence_refs": ["E-gateway-1"], "reason": "Flat"},
    ]}


def test_valid_ranking_remains_within_candidates():
    result = validate_response(json.dumps(response()), BASELINE, EVIDENCE)
    assert result.order == ("cache", "gateway")
    assert result.citation_valid is True
    assert result.fallback is None


def test_unknown_citation_preserves_baseline():
    candidate = response()
    candidate["ranking"][0]["evidence_refs"] = ["E-unknown-1"]
    result = validate_response(json.dumps(candidate), BASELINE, EVIDENCE)
    assert result.order == tuple(BASELINE)
    assert result.citation_valid is False
    assert result.fallback == "invalid_citations"


def test_duplicate_candidate_preserves_baseline():
    candidate = response()
    candidate["ranking"][1] = candidate["ranking"][0]
    result = validate_response(json.dumps(candidate), BASELINE, EVIDENCE)
    assert result.order == tuple(BASELINE)
    assert result.fallback == "invalid_permutation"


def test_no_provider_preserves_baseline_with_distinct_reason():
    result = validate_response(None, BASELINE, EVIDENCE)
    assert result.order == tuple(BASELINE)
    assert result.fallback == "provider_unavailable"
    assert result.citation_valid is None
