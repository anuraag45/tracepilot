"""Compare the upstream BARO run on the RE2-TT CPU stratum with paper Table 6."""

import argparse
import json
from pathlib import Path

import pandas as pd
from RCAEval.benchmark.evaluation import Evaluator
from RCAEval.benchmark.scoring import service_ranks
from RCAEval.classes.graph import Node
from RCAEval.e2e.baro import baro

from research.rcaeval import UPSTREAM_REVISION, WINDOW_MINUTES, prepare_metrics

PUBLISHED = {"top1": 0.47, "top3": 0.80, "avg5": 0.72}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("results/g0_reproduction.json"))
    args = parser.parse_args()
    index = pd.read_parquet(args.data / "cases.parquet")
    selected = index[(index.dataset == "RE2-TT") & (index.fault == "cpu")].sort_values("case")
    if len(selected) != 15 or selected.case.duplicated().any():
        raise ValueError("The pinned RE2-TT CPU stratum must contain 15 distinct cases")
    evaluator = Evaluator()
    for row in selected.itertuples(index=False):
        frame = pd.read_parquet(args.data / row.case / "metrics.parquet")
        metrics = prepare_metrics(frame, row.inject_time)
        ranks = service_ranks(baro(metrics, row.inject_time, dataset="re2-tt")["ranks"])
        evaluator.add_case(ranks=ranks, answer=Node(row.root_cause_service, "unknown"))
    measured = {
        "top1": evaluator.accuracy_service(1),
        "top3": evaluator.accuracy_service(3),
        "avg5": evaluator.average_service(5),
    }
    output = {
        "dataset": "RE2-TT",
        "fault": "cpu",
        "method": "BARO",
        "scope": "P0 reproduction only; not a dev selection or final test result",
        "count": evaluator.num,
        "window_minutes": WINDOW_MINUTES,
        "upstream_commit": UPSTREAM_REVISION,
        "published_source": "https://arxiv.org/html/2412.17015v5#S3.T6",
        "published_table_6": PUBLISHED,
        "measured": measured,
        "difference_at_published_precision": {
            name: round(round(value, 2) - PUBLISHED[name], 2) for name, value in measured.items()
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(f"BARO reproduction recorded for {evaluator.num} cases in {args.output}.")


if __name__ == "__main__":
    main()
