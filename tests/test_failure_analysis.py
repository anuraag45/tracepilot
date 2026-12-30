from pathlib import Path

import pytest

from scripts.failure_analysis import RUN_ID, audit_ledgers, json_file, request_fields


def checkpoint(prefix):
    path = Path("results/live_checkpoints") / f"dev-gemini-{prefix}"
    return (
        [request_fields(row) for row in json_file(path.with_suffix(".requests.json"))
         if row["run_id"] == RUN_ID],
        json_file(path.with_suffix(".rows.json")),
    )


def test_reconciles_restored_checkpoint_across_both_schedules():
    earlier_requests, earlier_rows = checkpoint("quota02")
    requests, exported = checkpoint("quota03")
    rows = {(method, row["repetition"], row["case"]): row
            for method, group in exported.items() for row in group}
    cases = [row["case"] for row in json_file(Path("results/dev_deterministic_rows.json"))["B0"]]

    result = audit_ledgers(cases, requests, rows, earlier_requests, earlier_rows)

    assert result["attempts"] == 898
    assert result["responses"] == result["fusion_verified"] == 748
    assert result["error_counts"]["503"] == 149
    assert result["error_counts"]["429"] == 1
    assert result["recovered_attempts"] == 150
    assert result["pending_failed_attempts"] == 0
    assert result["final_attempt_failure_rate"] is None
    assert sum(result["per_case_failures"].values()) == 150
    assert sum(result["distribution_over_dev_split"].values()) == 77

    # A ledger that has drifted from the saved response sequence must not be attributed.
    status, inp, out = requests[-1]
    requests[-1] = status, inp + 1, out
    with pytest.raises(ValueError, match="token counts differ"):
        audit_ledgers(cases, requests, rows, earlier_requests, earlier_rows)
