"""Freeze stratified development and held-out case identifiers."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import random

import pandas as pd

SEED = 42
REPRODUCTION_DATASET = "RE2-TT"
REPRODUCTION_FAULT = "cpu"


def split(index: pd.DataFrame) -> dict:
    groups = defaultdict(list)
    reproduction = []
    primary = index[index.suite == "RE2"].sort_values("case")
    if primary.case.duplicated().any() or primary.empty:
        raise ValueError("Expected a nonempty RE2 index with distinct case IDs")
    for row in primary.itertuples(index=False):
        if (row.dataset, row.fault) == (REPRODUCTION_DATASET, REPRODUCTION_FAULT):
            reproduction.append(row.case)
        else:
            groups[row.system, row.fault].append(row.case)
    rng = random.Random(SEED)
    strata = sorted(groups)
    rng.shuffle(strata)
    strata.sort(key=lambda group: -(len(groups[group]) * 3 % 10))
    total = sum(len(ids) for ids in groups.values())
    target = (total * 3 + 5) // 10
    floor = sum(len(ids) * 3 // 10 for ids in groups.values())
    extra = set(strata[: target - floor])
    dev, test = [], []
    for group in sorted(groups):
        ids = groups[group]
        rng.shuffle(ids)
        boundary = len(ids) * 3 // 10 + int(group in extra)
        dev.extend(ids[:boundary])
        test.extend(ids[boundary:])
    return {
        "dataset": "RE2",
        "seed": SEED,
        "dev_fraction": 0.3,
        "stratification": ["system", "fault"],
        "reproduction": sorted(reproduction),
        "dev": sorted(dev),
        "test": sorted(test),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    args = parser.parse_args()
    target = args.data / "splits.json"
    content = json.dumps(split(pd.read_parquet(args.data / "cases.parquet")), indent=2) + "\n"
    try:
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
    except FileExistsError:
        if target.read_text(encoding="utf-8") != content:
            raise SystemExit("Existing split differs from the frozen protocol.")


if __name__ == "__main__":
    main()
