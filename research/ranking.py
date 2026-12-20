"""Strict validation for evidence-linked, fixed-candidate rank responses."""

import json
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Ranking:
    order: tuple[str, ...]
    entries: tuple[dict, ...]
    fallback: str | None
    citation_valid: bool | None


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON contains a duplicate field")
        result[key] = value
    return result


def validate_response(raw, baseline, evidence_ids_by_service):
    candidates = tuple(baseline)
    candidate_set = set(candidates)
    if (not candidates or len(candidates) > 5 or len(candidate_set) != len(candidates)
            or set(evidence_ids_by_service) != candidate_set):
        raise ValueError("Expected one evidence-ID set per distinct shortlist candidate")
    known_ids = set().union(*evidence_ids_by_service.values())
    if raw is None:
        return Ranking(candidates, (), "provider_unavailable", None)
    if not isinstance(raw, str) or len(raw) > 32_768:
        return Ranking(candidates, (), "invalid_schema", None)
    try:
        payload = json.loads(raw, object_pairs_hook=unique_json_object)
    except (ValueError, RecursionError):
        return Ranking(candidates, (), "invalid_json", None)
    if not isinstance(payload, dict) or set(payload) != {"ranking"}:
        return Ranking(candidates, (), "invalid_schema", None)
    entries = payload["ranking"]
    if not isinstance(entries, list) or len(entries) != len(candidates):
        return Ranking(candidates, (), "invalid_schema", None)
    seen = set()
    citations_ok = True
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {
            "service", "confidence", "evidence_refs", "reason"
        }:
            return Ranking(candidates, (), "invalid_schema", None)
        service = entry["service"]
        if not isinstance(service, str) or service not in candidate_set or service in seen:
            return Ranking(candidates, (), "invalid_permutation", None)
        seen.add(service)
        confidence, refs, reason = entry["confidence"], entry["evidence_refs"], entry["reason"]
        if (type(confidence) not in {int, float} or not 0 <= confidence <= 1
                or not math.isfinite(confidence) or not isinstance(reason, str)
                or not reason.strip() or len(reason) > 500 or not isinstance(refs, list)
                or any(not isinstance(ref, str) for ref in refs)):
            return Ranking(candidates, (), "invalid_schema", None)
        if not refs or not set(refs) <= known_ids:
            citations_ok = False
    if not citations_ok:
        return Ranking(candidates, (), "invalid_citations", False)
    return Ranking(tuple(entry["service"] for entry in entries), tuple(entries), None, True)
