"""Reconcile the published final results offline, without provider credentials."""

from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from research.evaluation import breakdown, mcnemar, paired_intervals, summarize
from research.experiments import load_freeze, llm_summary, sample_failures, source_digest
from research.gemini import PACIFIC


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    frozen = load_freeze(source_digest(Path("data")))
    method = frozen["method"]
    report = read("results/test_ablations.json")
    rows = read("results/test_live_rows.json")
    split = read("data/splits.json")
    cases = sorted(split["test"])
    require(not set(cases).intersection(split["dev"]), "Split overlap")
    require(report["complete"] and report["split"] == "test" and report["selected"] == method
            and report["model"] == frozen["model"] and report["count"] == len(cases), "Unexpected final run")
    require(set(rows) == set(report["methods"]) == {"B0", "B1", method}, "Unexpected method")
    base = rows["B0"]
    for name, group in rows.items():
        require([r["case"] for r in group] == cases, f"Missing or duplicate cases for {name}")
        for ref, row in zip(base, group):
            require(all(row[k] == ref[k] for k in ("truth", "system", "fault", "trace_available", "candidates"))
                    and ref["ranking"] == ref["candidates"]
                    and sorted(row["ranking"]) == sorted(ref["candidates"]), "Inconsistent paired rankings")
        expected = llm_summary(group) if name == method else {
            **summarize(group), "breakdown": breakdown(group), "paired_vs_b0": paired_intervals(group)}
        require(expected == report["methods"][name], f"Statistics differ for {name}")
    live = rows[method]
    require(all(r["seed"] == frozen["seed"] and r["repetition"] == 1 for r in live)
            and len({r["response_key"] for r in live}) == len(cases), "Response identity mismatch")
    require(mcnemar(live) == report["mcnemar"], "McNemar mismatch")
    delta = report["methods"][method]["paired_vs_b0"]["top1_delta"]
    require(report["h1"]["supported"] == (delta["estimate"] > 0 and delta["ci95"][0] > 0), "H1 mismatch")
    require(sample_failures(live) == read("results/failure_sample.json"), "Failure sample mismatch")
    ledger = read("results/test_requests.json")
    archive = read("results/live_checkpoints/dev-gemini-quota14.requests.json")
    require(ledger[:len(archive)] == archive, "Dev attempt history changed")
    daily = Counter(datetime.fromtimestamp(r["at"], PACIFIC).date() for r in ledger)
    require(max(daily.values()) <= 450, "Pacific daily limit exceeded")
    attempts = [r for r in ledger if r["run_id"] == "test-gemini"]
    require(len(attempts) + len(archive) == len(ledger), "Unexpected run ID")
    require(len(attempts) == report["quota"]["generation_requests"], "Request total mismatch")
    require([(r["input_tokens"], r["output_tokens"]) for r in attempts if r["status"] == "ok"]
            == [(r["input_tokens"], r["output_tokens"]) for r in live], "Token ledger mismatch")
    events = [json.loads(line) for line in Path("results/test_run_log.jsonl").read_text().splitlines()]
    require(all(e["run_id"] == "test-gemini" for e in events)
            and [e["event"] for e in events].count("complete") == 1
            and events[-1]["event"] == "complete", "Expected one completed canonical run")
    print(f"Verified {len(cases)} paired cases, {len(attempts)} final attempts, and the frozen decision rule.")


if __name__ == "__main__":
    main()
