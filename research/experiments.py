"""Run deterministic dev comparisons and resumable Gemini ablations."""

import argparse
from collections import defaultdict
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import random
import sqlite3
import statistics
import sys
from tempfile import NamedTemporaryFile

import pandas as pd
from RCAEval.benchmark.scoring import service_ranks
from RCAEval.e2e.baro import baro

from research.evaluation import bootstrap_intervals, breakdown, paired_intervals, summarize
from research.evidence import make_packages
from research.fusion import fuse
from research.gemini import Gemini, MODEL, ProviderError
from research.ranking import validate_response
from research.rcaeval import prepare_metrics
from scripts.fetch_metrics import fetch

REPETITIONS = 3
ABLATIONS = ("M1", "M2", "M3")
CODE_FILES = ("experiments", "evaluation", "evidence", "fusion", "gemini", "ranking", "rcaeval")


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False, prefix=path.name,
                            suffix=".tmp", encoding="utf-8", newline="\n") as stream:
        temporary = Path(stream.name)
        stream.write(serialized)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def source_digest(data):
    digest = hashlib.sha256((data / "splits.json").read_bytes().replace(b"\r\n", b"\n"))
    for module in CODE_FILES:
        digest.update(Path(__file__).with_name(f"{module}.py").read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def check_smoke(client, data):
    marker = data / "gemini_smoke.json"
    key_id = hashlib.sha256(client.key.encode()).hexdigest()
    if not marker.is_file():
        raise ProviderError("structured_smoke_required")
    proof = json.loads(marker.read_text(encoding="utf-8"))
    if proof.get("key_binding") != key_id or proof.get("model") != MODEL or not proof.get("passed"):
        raise ProviderError("structured_smoke_required")
    return key_id


def smoke(client, data):
    try:
        check_smoke(client, data)
    except ProviderError:
        pass
    else:
        print("Structured smoke already verified for the configured credential.")
        return
    client.available()
    packages = [{"service": "gateway", "evidence": [
        {"id": "E-gateway-1", "kind": "metric", "anomaly_score": 10}
    ]}]
    response = client.generate(packages)
    result = validate_response(response.text, ["gateway"], {"gateway": {"E-gateway-1"}})
    if result.fallback:
        raise ProviderError("structured_smoke_invalid")
    write_json(data / "gemini_smoke.json", {
        "model": MODEL, "key_binding": hashlib.sha256(client.key.encode()).hexdigest(),
        "passed": True, "verified_at": utc(), "model_version": response.model_version,
    })
    print("Gemini accepted the one-candidate structured smoke request.")


def incident(row, case_dir, allow_fetch=False):
    if allow_fetch:
        fetch(case_dir.parent, f"{case_dir.name}/metrics.parquet")
        for signal in ("logs", "traces"):
            if getattr(row, f"has_{signal}"):
                fetch(case_dir.parent, f"{case_dir.name}/{signal}.parquet")
    metrics = pd.read_parquet(case_dir / "metrics.parquet")
    logs = pd.read_parquet(case_dir / "logs.parquet") if row.has_logs else None
    traces = pd.read_parquet(case_dir / "traces.parquet") if row.has_traces else None
    return metrics, logs, traces


def baro_candidates(metrics, injection, dataset):
    prepared = prepare_metrics(metrics, injection)
    ranks = service_ranks(baro(prepared, injection, dataset=dataset.lower())["ranks"])
    return [candidate.entity for candidate in ranks[:5]]


def row_metadata(row, candidates):
    return {"case": row.name, "truth": row.root_cause_service, "system": row.system,
            "fault": row.fault, "trace_available": bool(row.has_traces), "candidates": candidates}


def llm_summary(rows):
    repeats = defaultdict(list)
    for row in rows:
        repeats[row["repetition"]].append(row)
    by_run = [summarize(run) for _, run in sorted(repeats.items())]
    metrics = {}
    for metric in ("top1", "top3", "avg5", "candidate_recall_at5", "conditional_top1",
                   "conditional_top3"):
        values = [run[metric] for run in by_run if run[metric] is not None]
        metrics[metric] = {
            "mean": statistics.mean(values) if values else None,
            "std": statistics.stdev(values) if len(values) > 1 else None,
        }
    evaluated = len(rows)
    received = [row for row in rows if row["fallback"] != "provider_unavailable"]
    assessed = [row for row in rows if row["citation_valid"] is not None]
    return {"evaluated": evaluated, "per_repetition": by_run, "aggregate": metrics,
            "paired_vs_b0": paired_intervals(rows) if evaluated else None,
            "case_bootstrap": bootstrap_intervals(rows),
            "breakdown": breakdown(rows), "provider_responses": len(received),
            "invalid_output_rate": sum(bool(row["fallback"]) for row in received) / len(received)
            if received else None,
            "citation_validity_rate": sum(row["citation_valid"] is True for row in received)
            / len(received) if received else None,
            "citation_assessable_responses": len(assessed),
            "mean_latency_ms": statistics.mean(row["latency_ms"] for row in received) if received else None,
            "cost_per_case_usd": 0 if received else None}


def sample_failures(rows, limit=30, seed=42):
    """Cover strata in round-robin order and retain all failed repetitions for selected cases."""
    failures = defaultdict(list)
    for row in rows:
        if row["truth"] in row["ranking"][:1]:
            continue
        category = ("shortlist_miss" if row["truth"] not in row["candidates"] else
                    "output_fallback" if row["fallback"] else "rank_miss")
        failures[row["case"]].append({"repetition": row["repetition"], "category": category,
                                      "system": row["system"], "fault": row["fault"]})
    groups = defaultdict(list)
    for case, outcomes in sorted(failures.items()):
        groups[outcomes[0]["system"], outcomes[0]["fault"]].append(case)
    rng = random.Random(seed)
    for group in groups.values():
        rng.shuffle(group)
    sample = []
    while groups and len(sample) < limit:
        for key in sorted(groups):
            cases = groups[key]
            selected = cases.pop()
            sample.append({"case": selected, "outcomes": failures[selected]})
            if not cases:
                del groups[key]
            if len(sample) == limit:
                break
    return {"status": "agent-proposed, human review pending", "seed": seed,
            "eligible_cases": len(failures), "sample": sample}


def experiment(args):
    if args.run_id and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id) is None:
        raise ValueError("Run ID must be a short alphanumeric identifier")
    root = args.data / "experiments"
    root.mkdir(parents=True, exist_ok=True)
    split = "test" if args.final else "dev"
    run_id = args.run_id or f"{split}-{args.mode}"
    with closing(sqlite3.connect(root / f"{run_id}.lock.sqlite3", timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ValueError("That run ID is already in use") from None
        with closing(sqlite3.connect(root / f"{run_id}.sqlite3", timeout=15)) as db:
            return execute_experiment(args, root, run_id, db)


def execute_experiment(args, root, run_id, db):
    data = args.data
    splits = json.loads((data / "splits.json").read_text(encoding="utf-8"))
    split = "test" if args.final else "dev"
    index = pd.read_parquet(data / "cases.parquet").set_index("case")
    budgeted = args.mode == "gemini"
    if args.final and not budgeted:
        raise ValueError("Final benchmark requires the frozen live ablation experiment")
    client = Gemini(data / "gemini_quota.sqlite3") if budgeted else None
    key_binding = check_smoke(client, data) if budgeted else None
    digest = source_digest(data)
    if args.final:
        freeze = json.loads((root / "freeze.json").read_text(encoding="utf-8"))
        if freeze != {"source": digest, "model": MODEL, "dev_complete": True}:
            raise ValueError("Final run requires a matching, complete frozen dev experiment")
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS config (content TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS rows (method TEXT, repetition INT, case_id TEXT, "
                   "content TEXT, PRIMARY KEY(method,repetition,case_id))")
        shape = encoded({"source": digest, "split": split, "model": MODEL if budgeted else None,
                         "key_binding": key_binding})
        previous = db.execute("SELECT content FROM config").fetchone()
        if previous and previous[0] != shape:
            raise ValueError("Use a new run ID after changing the frozen experiment configuration")
        if not previous:
            db.execute("INSERT INTO config VALUES (?)", (shape,))

    def final_event(event, **details):
        if args.final:
            with Path("results/test_run_log.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(encoded({"run_id": run_id, "event": event, "at": utc(), **details}) + "\n")

    def checkpoint(method, repetition, case, row):
        with db:
            db.execute("INSERT INTO rows VALUES (?,?,?,?)", (method, repetition, case, encoded(row)))

    final_event("start")
    known = set(db.execute("SELECT method, repetition, case_id FROM rows"))
    repetitions = range(1, (REPETITIONS if args.final else 1) + 1)
    pause = None
    for case_id, row in index.loc[splits[split]].iterrows():
        methods = [("B0", 1), ("B1", 1)]
        if budgeted:
            methods += [(method, rep) for rep in repetitions for method in ABLATIONS]
        pending = [(method, rep) for method, rep in methods if (method, rep, case_id) not in known]
        if not pending:
            continue
        metrics, logs, traces = incident(row, data / case_id, allow_fetch=args.final)
        candidates = baro_candidates(metrics, row.inject_time, row.dataset)
        if not candidates:
            raise ValueError("BARO returned an empty candidate set")
        meta = row_metadata(row, candidates)
        for method, repetition in pending:
            if method == "B0":
                checkpoint(method, repetition, case_id, {**meta, "ranking": candidates})
                continue
            packages = make_packages(candidates, metrics, row.inject_time,
                                     logs=logs if method != "M1" else None,
                                     traces=traces if method in {"B1", "M3"} else None)
            if method == "B1":
                checkpoint(method, repetition, case_id, {**meta, "ranking": fuse(packages)})
                continue
            try:
                response = client.generate(packages)
            except ProviderError as exc:
                pause = exc.code
                break
            ids = {item["service"]: {entry["id"] for entry in item["evidence"]} for item in packages}
            result = validate_response(response.text, candidates, ids)
            telemetry = asdict(response)
            del telemetry["text"]
            checkpoint(method, repetition, case_id, {
                **meta, **telemetry, "ranking": list(result.order), "repetition": repetition,
                "fallback": result.fallback, "citation_valid": result.citation_valid,
            })
        if pause:
            break

    stored = defaultdict(list)
    for method, content in db.execute("SELECT method,content FROM rows ORDER BY repetition, case_id"):
        stored[method].append(json.loads(content))
    count = len(splits[split])
    required = {"B0": count, "B1": count}
    if budgeted:
        required.update({method: count * len(repetitions) for method in ABLATIONS})
    complete = all(len(stored[method]) == expected for method, expected in required.items())
    report = {"split": split, "count": count, "complete": complete, "mode": args.mode,
              "model": MODEL if budgeted else None, "required": required, "pause": pause,
              "methods": {key: (llm_summary(rows) if key in ABLATIONS else
                                {**summarize(rows), "breakdown": breakdown(rows),
                                 "paired_vs_b0": paired_intervals(rows)})
                          for key, rows in stored.items()}}
    report_path = Path("results") / ("test_ablations.json" if args.final else
                                    "dev_ablations.json" if budgeted else "dev_deterministic.json")
    if complete:
        if args.final:
            paired = report["methods"]["M3"]["paired_vs_b0"]["top1_delta"]
            report["h1"] = {"supported": paired["estimate"] > 0 and paired["ci95"][0] > 0,
                            "decision_rule": "M3 paired Top-1 delta and its lower 95% bound above zero"}
            write_json(Path("results/failure_sample.json"), sample_failures(stored["M3"]))
        write_json(root / f"{run_id}.report.json", report)
        write_json(report_path, report)
    else:
        write_json(root / f"{run_id}.progress.json", report)
    if complete and args.freeze:
        if args.final or not budgeted:
            raise ValueError("Freeze is only defined for a complete Gemini dev run")
        write_json(root / "freeze.json", {"source": digest, "model": MODEL, "dev_complete": True})
    final_event("complete" if complete else "paused", staged={key: len(rows) for key, rows in stored.items()},
                pause=pause)
    print(f"{split}: {'complete' if complete else 'paused'}; checkpoint {run_id}")
    return 0 if complete else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--mode", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--run-id")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--require-final", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.require_final and not args.final:
        parser.error("The held-out benchmark requires the explicit --final flag.")
    try:
        if args.smoke:
            smoke(Gemini(args.data / "gemini_quota.sqlite3"), args.data)
            return 0
        return experiment(args)
    except ProviderError as exc:
        print(f"Gemini paused: {exc.code}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
