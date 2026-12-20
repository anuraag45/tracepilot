"""Download only available public logs and traces for the frozen dev split."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import pandas as pd

from scripts.fetch_metrics import fetch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    args = parser.parse_args()
    index = pd.read_parquet(args.data / "cases.parquet").set_index("case")
    splits = json.loads((args.data / "splits.json").read_text(encoding="utf-8"))
    files = []
    for case, row in index.loc[splits["dev"]].iterrows():
        if row.has_logs:
            files.append(f"{case}/logs.parquet")
        if row.has_traces:
            files.append(f"{case}/traces.parquet")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda path: fetch(args.data, path), files))
    print(f"Verified local presence of {len(files)} pinned dev telemetry files.")


if __name__ == "__main__":
    main()
