"""Verify the serial dev request ledger against insertion-ordered checkpoint rows."""
from collections import Counter
import json
from pathlib import Path
import sqlite3

from research.experiments import ABLATIONS, PROTOCOL, score_fusion, write_json


def audit():
    cases = json.loads(Path("data/splits.json").read_text())["dev"]
    with sqlite3.connect("file:data/gemini_quota.sqlite3?mode=ro", uri=True) as db:
        requests = db.execute("SELECT status,input_tokens,output_tokens FROM attempts "
                              "WHERE run_id='dev-gemini' ORDER BY rowid").fetchall()
    with sqlite3.connect("file:data/experiments/dev-gemini.sqlite3?mode=ro", uri=True) as db:
        rows = {(m, rep, case): json.loads(content) for m, rep, case, content in
                db.execute("SELECT method,repetition,case_id,content FROM rows ORDER BY rowid")}
    raw = [key for key in rows if key[0] in ABLATIONS]
    assert len(rows) == 2 * len(raw)
    assert len({rows[k]["response_key"] for k in raw}) == len(raw)
    failures = Counter(dict.fromkeys(cases, 0))
    kinds = Counter(dict.fromkeys(["429", "503", "timeout", "malformed_json", "safety_block"], 0))
    pending = done = 0
    for status, inp, out in requests:
        if status != "ok":
            kinds[status.removeprefix("gemini_http_")] += 1
            pending += 1
            continue
        method, rep, case = raw[done]
        row = rows[raw[done]]
        assert (inp, out) == (row["input_tokens"], row["output_tokens"])
        assert row["seed"] == PROTOCOL["dev_seeds"][rep - 1] and case in cases
        combined = row["candidates"] if row["fallback"] else score_fusion(
            row["candidates"], row["baro_scores"], row["ranking"])
        assert combined == rows[method + "_fusion", rep, case]["ranking"]
        failures[case] += pending
        pending = 0
        done += 1
    assert done == len(raw)
    total = len(cases) * len(ABLATIONS) * len(PROTOCOL["dev_seeds"])
    return {
        "run": "dev-gemini", "attempts": len(requests), "responses": done, "planned": total,
        "error_counts": dict(kinds), "failed_attempts": sum(kinds.values()),
        "attempt_failure_rate": sum(kinds.values()) / len(requests),
        "final_attempt_failure_rate": sum(kinds.values()) / len(requests) if done == total else None,
        "pending_failed_attempts": pending, "recovered_attempts": sum(failures.values()),
        "attribution": "Inferred from serial retries before next success, matched by SQLite rowid and token counts. "
                       "Smoke excluded. Unfinished retry chains remain unassigned.",
        "per_case_failures": dict(failures), "repeated_failure_cases": sorted(k for k in cases if failures[k] > 1),
        "distribution_over_dev_split": dict(sorted(Counter(failures.values()).items())),
        "observed_cases": len({k[2] for k in raw}), "fusion_verified": done,
        "by_repetition": dict(Counter(k[1] for k in raw)),
    }


if __name__ == "__main__":
    write_json(Path("results/failure_analysis.json"), audit())
