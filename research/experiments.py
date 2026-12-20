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
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile

import pandas as pd
from RCAEval.benchmark.scoring import service_ranks, to_service
from RCAEval.e2e.baro import baro

from research.evaluation import bootstrap_intervals, breakdown, mcnemar, paired_intervals, summarize
from research.evidence import make_packages, SYSTEM_PROMPT
from research.fusion import fuse
from research.gemini import Gemini, MODEL, ProviderError
from research.ranking import validate_response
from research.rcaeval import prepare_metrics
from scripts.fetch_metrics import fetch

PROTOCOL_PATH = Path(__file__).with_name("protocol.json")
PROTOCOL = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
ABLATIONS = tuple(PROTOCOL["configurations"])
LIVE_METHODS = tuple(name for variant in ABLATIONS for name in (variant, variant + "_fusion"))
FROZEN_PATH = Path("research/frozen_config.json")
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
    digest.update(PROTOCOL_PATH.read_bytes().replace(b"\r\n", b"\n"))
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
    response = client.generate(packages, seed=42, max_attempts=1)
    result = validate_response(response.text, ["gateway"], {"gateway": {"E-gateway-1"}})
    if result.fallback:
        raise ProviderError("structured_smoke_invalid")
    write_json(data / "gemini_smoke.json", {
        "model": MODEL, "key_binding": hashlib.sha256(client.key.encode()).hexdigest(),
        "passed": True, "verified_at": utc(), "model_version": response.model_version,
    })
    write_json(Path("results/llm_smoke.json"), {"model": MODEL, "status": "passed",
                                                  "latency_ms": response.latency_ms, "schema_valid": True})
    print("Gemini accepted the one-candidate structured smoke request.")


def run_smoke(data):
    started = time.monotonic()
    client = None
    try:
        client = Gemini(data / "gemini_quota.sqlite3", run_id="smoke")
        smoke(client, data)
    except ProviderError as exc:
        write_json(Path("results/llm_smoke.json"), {
            "model": MODEL, "status": exc.code,
            "latency_ms": round((time.monotonic() - started) * 1000) if client else None,
            "schema_valid": False if exc.code == "structured_smoke_invalid" else None,
        })
        raise
    finally:
        quota = client.usage() if client else {
            "generation_requests": 0, "requests_with_token_usage": 0,
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
            "requests_with_total_token_usage": 0,
        }
        write_json(Path("results/llm_smoke_quota.json"), quota)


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
    return baro_shortlist(metrics, injection, dataset)[0]


def baro_shortlist(metrics, injection, dataset):
    prepared = prepare_metrics(metrics, injection)
    result = baro(prepared, injection, dataset=dataset.lower())
    ranks = service_ranks(result["ranks"])
    candidates = [candidate.entity for candidate in ranks[:5]]
    scores = {}
    for indicator in result["ranks"]:
        service = to_service(indicator)
        if service in candidates and service not in scores:
            scores[service] = result["scores"][indicator]
    return candidates, scores


def score_fusion(candidates, scores, ranking):
    """Normalize BARO's service scores and the LLM rank score, with a stable tie break."""
    low, high = min(scores.values()), max(scores.values())
    if high == low:
        normalized = {name: 0.5 for name in candidates}
    else:
        normalized = {name: (scores[name] - low) / (high - low) for name in candidates}
    width = max(1, len(candidates) - 1)
    return sorted(candidates, key=lambda name: (
        -(normalized[name] + 1 - ranking.index(name) / width) / 2,
        candidates.index(name),
    ))


def response_key(run_id, seed, variant, packages):
    return hashlib.sha256(encoded([MODEL, run_id, seed, variant, packages]).encode()).hexdigest()


def load_freeze(digest):
    if not FROZEN_PATH.is_file():
        raise ValueError("A committed dev freeze is required")
    actual = FROZEN_PATH.read_bytes().replace(b"\r\n", b"\n")
    committed = subprocess.run(["git", "show", f"HEAD:{FROZEN_PATH.as_posix()}"],
                               capture_output=True, check=False)
    if committed.returncode or committed.stdout.replace(b"\r\n", b"\n") != actual:
        raise ValueError("Commit the exact frozen configuration before held-out evaluation")
    freeze = json.loads(actual)
    dev = Path("results/dev_ablations.json").read_bytes().replace(b"\r\n", b"\n")
    if (freeze["source"] != digest or freeze["model"] != MODEL
            or freeze["dev_report_sha256"] != hashlib.sha256(dev).hexdigest()
            or not json.loads(dev)["complete"] or freeze["method"] not in LIVE_METHODS
            or not freeze["method"].startswith("M3") or freeze["seed"] != PROTOCOL["heldout_seed"]):
        raise ValueError("The frozen configuration does not match the complete dev experiment")
    return freeze


def freeze_dev(report_path, report, digest):
    candidates = sorted(name for name in LIVE_METHODS if name.startswith("M3"))
    selected = max(candidates, key=lambda name: tuple(
        report["methods"][name]["aggregate"][metric]["mean"] for metric in ("top1", "top3", "avg5")
    ))
    variant = PROTOCOL["configurations"][selected.removesuffix("_fusion")]
    frozen = {"source": digest, "model": MODEL, "method": selected,
              "prompt": SYSTEM_PROMPT + " " + PROTOCOL["prompts"][variant["prompt"]],
              "configuration": variant, "selection": PROTOCOL["selection"],
              "temperature": 0, "maxOutputTokens": 1024,
              "fusion": PROTOCOL["score_fusion"] if selected.endswith("_fusion") else None,
              "seed": PROTOCOL["heldout_seed"], "dev_report_sha256": hashlib.sha256(
                  report_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
    if FROZEN_PATH.exists():
        if json.loads(FROZEN_PATH.read_text(encoding="utf-8")) != frozen:
            raise ValueError("A different freeze already exists")
    else:
        write_json(FROZEN_PATH, frozen)
    print("Commit research/frozen_config.json before starting the held-out run.")


def row_metadata(row, candidates):
    return {"case": row.name, "truth": row.root_cause_service, "system": row.system,
            "fault": row.fault, "trace_available": bool(row.has_traces), "candidates": candidates}


def llm_summary(rows):
    repeats = defaultdict(list)
    for row in rows:
        repeats[row["repetition"]].append(row)
    by_run = [{"repetition": repetition, "seed": run[0]["seed"], **summarize(run)}
              for repetition, run in sorted(repeats.items())]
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
    if args.final and args.run_id not in (None, "test-gemini"):
        raise ValueError("Held-out work uses only the canonical test-gemini run ID")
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
    budgeted = args.mode == "gemini"
    if args.final and not budgeted:
        raise ValueError("Final benchmark requires the frozen live ablation experiment")
    client = Gemini(data / "gemini_quota.sqlite3", run_id=run_id) if budgeted else None
    key_binding = check_smoke(client, data) if budgeted else None
    digest = source_digest(data)
    freeze = load_freeze(digest) if args.final else None
    if args.final and Path("results/test_ablations.json").exists():
        raise ValueError("Held-out evaluation already completed")
    index = pd.read_parquet(data / "cases.parquet").set_index("case")
    reuse_dev = budgeted and not args.final
    deterministic = json.loads(Path("results/dev_deterministic.json").read_text(encoding="utf-8")) if reuse_dev else None
    if reuse_dev and (not deterministic["complete"] or deterministic["count"] != len(splits["dev"])):
        raise ValueError("A complete saved deterministic dev comparison is required")
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS config (content TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS rows (method TEXT, repetition INT, case_id TEXT, "
                   "content TEXT, PRIMARY KEY(method,repetition,case_id))")
        db.execute("CREATE TABLE IF NOT EXISTS shortlist (case_id TEXT PRIMARY KEY, content TEXT)")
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
    seeds = [freeze["seed"]] if args.final else PROTOCOL["dev_seeds"]
    live_variants = [freeze["method"].removesuffix("_fusion")] if args.final else ABLATIONS
    live_methods = [freeze["method"]] if args.final else LIVE_METHODS
    pause = None
    # Drain each repetition across the full split before starting another.
    schedule = ((rep, case_id, row) for rep in range(1, len(seeds) + 1 if reuse_dev else 2)
                for case_id, row in index.loc[splits[split]].iterrows())
    for rep, case_id, row in schedule:
        methods = [] if reuse_dev else [("B0", 1), ("B1", 1)]
        if budgeted:
            methods += [(variant, rep) for variant in live_variants]
        pending = [(method, rep) for method, rep in methods if (method, rep, case_id) not in known]
        if not pending:
            continue
        metrics, logs, traces = incident(row, data / case_id, allow_fetch=args.final)
        shortlist = db.execute("SELECT content FROM shortlist WHERE case_id=?", (case_id,)).fetchone()
        if shortlist:
            candidates, baro_scores = json.loads(shortlist[0])
        else:
            candidates, baro_scores = baro_shortlist(metrics, row.inject_time, row.dataset)
            with db:
                db.execute("INSERT INTO shortlist VALUES (?,?)", (case_id, encoded([candidates, baro_scores])))
        if not candidates:
            raise ValueError("BARO returned an empty candidate set")
        meta = row_metadata(row, candidates)
        for method, repetition in pending:
            if method == "B0":
                checkpoint(method, repetition, case_id, {**meta, "ranking": candidates})
                continue
            config = PROTOCOL["configurations"].get(method)
            signals = config["signals"] if config else ("metrics", "logs", "traces")
            packages = make_packages(candidates, metrics, row.inject_time,
                                     logs=logs if "logs" in signals else None,
                                     traces=traces if "traces" in signals else None)
            if method == "B1":
                checkpoint(method, repetition, case_id, {**meta, "ranking": fuse(packages)})
                continue
            try:
                seed = seeds[repetition - 1]
                prompt = SYSTEM_PROMPT + " " + PROTOCOL["prompts"][config["prompt"]]
                response = client.generate(packages, seed=seed, prompt=prompt)
            except ProviderError as exc:
                pause = exc.code
                break
            ids = {item["service"]: {entry["id"] for entry in item["evidence"]} for item in packages}
            result = validate_response(response.text, candidates, ids)
            telemetry = asdict(response)
            del telemetry["text"]
            raw = {
                **meta, **telemetry, "ranking": list(result.order), "repetition": repetition, "seed": seed,
                "response_key": response_key(run_id, seed, method, packages),
                "baro_scores": baro_scores,
                "fallback": result.fallback, "citation_valid": result.citation_valid,
            }
            combined = candidates if result.fallback else score_fusion(candidates, baro_scores, list(result.order))
            # Atomic checkpoint: derived score fusion has no second provider request.
            with db:
                for name, order in ((method, raw["ranking"]), (method + "_fusion", combined)):
                    db.execute("INSERT INTO rows VALUES (?,?,?,?)",
                               (name, repetition, case_id, encoded({**raw, "ranking": order})))
        if pause:
            break

    stored = defaultdict(list)
    for method, content in db.execute("SELECT method,content FROM rows ORDER BY repetition, case_id"):
        stored[method].append(json.loads(content))
    count = len(splits[split])
    required = {"B0": count, "B1": count}
    if reuse_dev:
        required = {}
    if budgeted:
        required.update({method: count * len(seeds) for method in live_methods})
    complete = all(len(stored[method]) == expected for method, expected in required.items())
    included = {key: rows for key, rows in stored.items() if not args.final or key in required}
    report = {"split": split, "count": count, "complete": complete, "mode": args.mode,
              "model": MODEL if budgeted else None, "required": required, "pause": pause,
              "methods": {key: (llm_summary(rows) if key in LIVE_METHODS else
                                {**summarize(rows), "breakdown": breakdown(rows),
                                 "paired_vs_b0": paired_intervals(rows)})
                          for key, rows in included.items()}}
    if reuse_dev:
        report["methods"].update(deterministic["methods"])
        report["reused_baselines"] = "results/dev_deterministic.json"
    if budgeted:
        report["quota"] = client.usage()
        # Every published statistic is reproducible from per-case rows.
        write_json(root / f"{run_id}.rows.json", dict(included))
        write_json(Path("results/llm_progress.json"), report)
    report_path = Path("results") / ("test_ablations.json" if args.final else
                                    "dev_ablations.json" if budgeted else "dev_deterministic.json")
    if complete:
        if args.final:
            selected = freeze["method"]
            paired = report["methods"][selected]["paired_vs_b0"]["top1_delta"]
            report["selected"] = selected
            report["mcnemar"] = mcnemar(stored[selected])
            report["h1"] = {"supported": paired["estimate"] > 0 and paired["ci95"][0] > 0,
                            "decision_rule": "Frozen method paired Top-1 delta and lower 95% bound above zero"}
            write_json(Path("results/failure_sample.json"), sample_failures(stored[selected]))
        if budgeted:
            write_json(Path("results") / f"{split}_live_rows.json", dict(included))
        write_json(root / f"{run_id}.report.json", report)
        write_json(report_path, report)
    else:
        write_json(root / f"{run_id}.progress.json", report)
    if complete and args.freeze:
        if args.final or not budgeted:
            raise ValueError("Freeze is only defined for a complete Gemini dev run")
        freeze_dev(report_path, report, digest)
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
            run_smoke(args.data)
            return 0
        return experiment(args)
    except ProviderError as exc:
        print(f"Gemini paused: {exc.code}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
