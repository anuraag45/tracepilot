"""Run the paper's RCAEval baseline inventory on the frozen development split."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pandas as pd
from RCAEval.benchmark.evaluation import Evaluator
from RCAEval.classes.graph import Node

from research.baseline_worker import METHODS
from research.rcaeval import UPSTREAM_REVISION


def run_method(method, data, run, limit, rcd_python):
    details = run / f"{method}.jsonl"
    interpreter = rcd_python if method in {"rcd", "mmrcd"} and rcd_python else sys.executable
    command = [interpreter, "-m", "research.baseline_worker", method,
               "--data", str(data), "--rows", str(details)]
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", PYTHONHASHSEED="42")
    started = time.monotonic()
    with (run / f"{method}.log").open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env,
                                    timeout=limit, check=False)
            process = "completed" if result.returncode == 0 else "failed"
        except subprocess.TimeoutExpired:
            process = "timeout"
    rows = []
    if details.is_file():
        for line in details.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                if process != "timeout":
                    raise
    return method, process, round(time.monotonic() - started, 3), rows


def score(rows, labels):
    evaluator = Evaluator()
    for row in rows:
        evaluator.add_case(
            ranks=[Node(service, "unknown") for service in row["ranking"]],
            answer=Node(labels[row["case"]], "unknown"),
        )
    return {
        "top1": evaluator.accuracy_service(1),
        "top3": evaluator.accuracy_service(3),
        "avg5": evaluator.average_service(5),
        "retrieval_at5": evaluator.accuracy_service(5),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("results/dev_baselines.json"))
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--rcd-python", default=os.getenv("RCD_PYTHON"))
    parser.add_argument("--retry", nargs="+", choices=METHODS, help="Retry named methods, retaining other outcomes.")
    args = parser.parse_args()
    if args.timeout < 1 or args.jobs < 1:
        parser.error("Timeout and job count must be positive.")
    splits = json.loads((args.data / "splits.json").read_text(encoding="utf-8"))
    dev = set(splits["dev"])
    if not dev or dev.intersection(splits["test"] + splits["reproduction"]):
        raise ValueError("Development split is empty or crosses a holdout boundary")
    index = pd.read_parquet(args.data / "cases.parquet").set_index("case")
    labels = index.loc[sorted(dev), "root_cause_service"].to_dict()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run = args.data / "baseline_runs" / run_id
    run.mkdir(parents=True)
    report = {"split": "dev", "count": len(dev), "run_id": run_id,
              "upstream_commit": UPSTREAM_REVISION, "timeout_seconds": args.timeout,
              "selection": "Full dev coverage; descending Top-1, Top-3, Avg@5; ascending method name",
              "methods": {}}
    if args.retry:
        previous = json.loads(args.output.read_text(encoding="utf-8"))
        for key in ("split", "count", "upstream_commit", "timeout_seconds", "selection"):
            if previous[key] != report[key]:
                raise ValueError(f"Cannot carry over methods with incompatible {key}")
        report["parent_run_id"] = previous["run_id"]
        report["methods"] = previous["methods"]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        def execute(method):
            return run_method(method, args.data, run, args.timeout, args.rcd_python)

        runs = pool.map(execute, args.retry or METHODS)
        for method, process, elapsed, rows in runs:
            valid = [row for row in rows if row["status"] == "ok"]
            eligible = process == "completed" and {row["case"] for row in valid} == dev
            counts = Counter(row["status"] for row in rows)
            report["methods"][method] = {
                "process": process, "seconds": elapsed, "coverage": len(valid),
                "eligible": eligible, "outcomes": dict(counts), "scores": score(valid, labels),
                "diagnostics": list(dict.fromkeys(
                    row["error"] for row in rows if "error" in row
                ))[:4],
            }
            print(f"{method}: {process}, scored {len(valid)}/{len(dev)}", flush=True)
    eligible = sorted(method for method, result in report["methods"].items() if result["eligible"])
    priority = ("top1", "top3", "avg5")
    winner = max(eligible, key=lambda name: tuple(
        report["methods"][name]["scores"][key] for key in priority
    ), default=None)
    report["b0"] = winner
    args.output.parent.mkdir(parents=True, exist_ok=True)
    archive = args.output.parent / "baseline_runs"
    archive.mkdir(exist_ok=True)
    content = json.dumps(report, indent=2, allow_nan=False) + "\n"
    (archive / f"{run_id}.json").write_text(content, encoding="utf-8")
    partial = args.output.with_suffix(".tmp")
    partial.write_text(content, encoding="utf-8")
    partial.replace(args.output)
    if winner is None:
        raise SystemExit("No eligible B0. See the persisted run report.")


if __name__ == "__main__":
    main()
