"""Verify serial dev attempts using the two recorded experiment schedules."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from research.experiments import ABLATIONS, PROTOCOL, score_fusion, write_json

RUN_ID = "dev-gemini"
ORDER_CHANGE = Path("results/live_checkpoints/dev-gemini-quota02")


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def request_fields(row):
    return row["status"], row["input_tokens"], row["output_tokens"]


def ordered_responses(rows, previous_rows, cases):
    """Quota02 used case-first order. Later runs drain remaining repetitions."""
    case_order = {case: index for index, case in enumerate(sorted(cases))}
    method_order = {method: index for index, method in enumerate(ABLATIONS)}
    earlier = {(method, row["repetition"], row["case"]): row
               for method in ABLATIONS for row in previous_rows[method]}
    raw = {key for key in rows if key[0] in ABLATIONS}
    if len(rows) != 2 * len(raw) or not earlier.keys() <= raw:
        raise ValueError("Checkpoint is missing archived responses or raw/fusion pairs")
    if any(rows[key] != row for key, row in earlier.items()):
        raise ValueError("Checkpoint changed a response from the published quota02 archive")
    if len({rows[key]["response_key"] for key in raw}) != len(raw):
        raise ValueError("Checkpoint contains duplicate response keys")
    case_first = sorted(earlier, key=lambda key: (case_order[key[2]], key[1], method_order[key[0]]))
    repetition_first = sorted(raw - earlier.keys(), key=lambda key: (key[1], case_order[key[2]], method_order[key[0]]))
    return case_first, repetition_first


def audit_ledgers(cases, requests, rows, previous_requests, previous_rows):
    old_order, new_order = ordered_responses(rows, previous_rows, cases)
    if requests[:len(previous_requests)] != previous_requests:
        raise ValueError("Dev ledger does not extend the archived quota02 request sequence")
    failures = Counter(dict.fromkeys(cases, 0))
    kinds = Counter(dict.fromkeys(["429", "503", "timeout", "malformed_json", "safety_block"], 0))
    pending = recovered = 0
    phases = ((previous_requests, old_order), (requests[len(previous_requests):], new_order))
    for attempts, order in phases:
        if pending:
            raise ValueError("An unfinished retry chain crosses the recorded schedule change")
        done = 0
        for status, inp, out in attempts:
            if status != "ok":
                kind = ("429" if status in {"provider_quota_paused_http_429", "provider_quota_paused_http_429_quota_zero"}
                        else status.removeprefix("gemini_http_"))
                kinds[kind] += 1
                pending += 1
                continue
            if done >= len(order):
                raise ValueError("Dev ledger contains a successful attempt without a saved response")
            method, rep, case = key = order[done]
            row = rows[key]
            if (inp, out) != (row["input_tokens"], row["output_tokens"]):
                raise ValueError(f"Dev ledger token counts differ from the expected response at {key}")
            if row["seed"] != PROTOCOL["dev_seeds"][rep - 1]:
                raise ValueError(f"Checkpoint seed differs from the dev protocol at {key}")
            combined = row["candidates"] if row["fallback"] else score_fusion(
                row["candidates"], row["baro_scores"], row["ranking"])
            if combined != rows[method + "_fusion", rep, case]["ranking"]:
                raise ValueError(f"Saved fusion ranking differs from recomputation at {key}")
            failures[case] += pending
            recovered += pending
            pending = 0
            done += 1
        if done != len(order):
            raise ValueError("Saved dev responses are missing successful ledger attempts")
    raw = old_order + new_order
    total = len(cases) * len(ABLATIONS) * len(PROTOCOL["dev_seeds"])
    return {
        "run": RUN_ID, "attempts": len(requests), "responses": len(raw), "planned": total,
        "error_counts": dict(kinds), "failed_attempts": sum(kinds.values()),
        "attempt_failure_rate": sum(kinds.values()) / len(requests) if requests else None,
        "final_attempt_failure_rate": sum(kinds.values()) / len(requests) if len(raw) == total else None,
        "pending_failed_attempts": pending, "recovered_attempts": recovered,
        "attribution": "Inferred from serial retries before the next success, checked against the recorded "
                       "case-first and repetition-first schedules and successful token counts. "
                       "Smoke excluded. Unfinished retry chains remain unassigned.",
        "per_case_failures": dict(failures), "repeated_failure_cases": sorted(k for k in cases if failures[k] > 1),
        "distribution_over_dev_split": dict(sorted(Counter(failures.values()).items())),
        "observed_cases": len({k[2] for k in raw}), "fusion_verified": len(raw),
        "by_repetition": dict(Counter(k[1] for k in raw)),
    }


def audit():
    cases = [row["case"] for row in json_file(Path("results/dev_deterministic_rows.json"))["B0"]]
    with closing(sqlite3.connect("file:data/gemini_quota.sqlite3?mode=ro", uri=True)) as db:
        requests = db.execute("SELECT status,input_tokens,output_tokens FROM attempts "
                              "WHERE run_id=? ORDER BY rowid", (RUN_ID,)).fetchall()
    with closing(sqlite3.connect("file:data/experiments/dev-gemini.sqlite3?mode=ro", uri=True)) as db:
        rows = {(m, rep, case): json.loads(content) for m, rep, case, content in
                db.execute("SELECT method,repetition,case_id,content FROM rows")}
    previous_requests = [request_fields(row) for row in json_file(ORDER_CHANGE.with_suffix(".requests.json"))
                         if row["run_id"] == RUN_ID]
    previous_rows = json_file(ORDER_CHANGE.with_suffix(".rows.json"))
    return audit_ledgers(cases, requests, rows, previous_requests, previous_rows)


if __name__ == "__main__":
    write_json(Path("results/failure_analysis.json"), audit())
