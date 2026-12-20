"""Export saved dev-only case rankings and report paired effects without rerunning models."""

from contextlib import closing
import argparse
import json
from pathlib import Path
import sqlite3

from research.evaluation import bootstrap_intervals, mcnemar, summarize
from research.experiments import write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = Path("data")
    report = json.loads(Path("results/dev_deterministic.json").read_text(encoding="utf-8"))
    split = json.loads((data / "splits.json").read_text(encoding="utf-8"))
    rows_path = Path("results/dev_deterministic_rows.json")
    if rows_path.exists():
        rows = json.loads(rows_path.read_text(encoding="utf-8"))
    else:
        if args.check:
            raise ValueError("Saved dev rows are required for verification")
        checkpoint = data / "experiments/dev-offline-verified.sqlite3"
        with closing(sqlite3.connect(checkpoint.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            rows = {method: [json.loads(row[0]) for row in db.execute(
                "SELECT content FROM rows WHERE method=? ORDER BY case_id", (method,)
            )] for method in ("B0", "B1")}
    for method, incidents in rows.items():
        if sorted(row["case"] for row in incidents) != sorted(split["dev"]):
            raise ValueError("Saved rankings do not match the frozen dev case list")
        measured = summarize(incidents)
        for metric, value in measured.items():
            if abs(report["methods"][method][metric] - value) > 1e-12:
                raise ValueError("Saved raw rankings differ from the archived dev scores")
    paired = mcnemar(rows["B1"])
    draw = bootstrap_intervals(rows["B1"])
    effect = {
        "split": "dev", "n": len(rows["B0"]), "conditional_n": summarize(rows["B0"])["conditional_n"],
        "top1_net_cases": paired["wins"] - paired["losses"],
        "top3_net_cases": sum(row["truth"] in row["ranking"][:3] for row in rows["B1"])
        - sum(row["truth"] in row["ranking"][:3] for row in rows["B0"]),
        "candidate_recall_net_cases": sum(row["truth"] in row["candidates"][:5] for row in rows["B1"])
        - sum(row["truth"] in row["candidates"][:5] for row in rows["B0"]),
        "paired": draw, "mcnemar_top1": paired,
    }
    effect_path = Path("results/dev_effects.json")
    if args.check:
        if json.loads(effect_path.read_text(encoding="utf-8")) != effect:
            raise ValueError("Paired effects differ from the saved dev rows")
    else:
        write_json(rows_path, rows)
        write_json(effect_path, effect)


if __name__ == "__main__":
    main()
