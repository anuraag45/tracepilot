"""Fetch only the pinned public case index and metrics needed for baseline runs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
from urllib.request import urlopen

import pandas as pd

REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
BASE = f"https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{REVISION}"


def fetch(root: Path, relative: str) -> None:
    destination = root / relative
    if destination.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(".partial")
    try:
        with urlopen(f"{BASE}/{relative}", timeout=90) as source, partial.open("wb") as sink:
            shutil.copyfileobj(source, sink)
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--g0", action="store_true")
    selection.add_argument("--dev", action="store_true")
    selection.add_argument("--test", action="store_true", help="Fetch only metrics for the frozen test split")
    args = parser.parse_args()
    fetch(args.data, "cases.parquet")
    index = pd.read_parquet(args.data / "cases.parquet")
    selected = index[index.suite == "RE2"]
    if args.g0:
        selected = selected[(selected.dataset == "RE2-TT") & (selected.fault == "cpu")]
    else:
        splits = json.loads((args.data / "splits.json").read_text(encoding="utf-8"))
        selected = selected[selected.case.isin(splits["test" if args.test else "dev"])]
    files = [f"{case}/metrics.parquet" for case in sorted(selected.case)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda name: fetch(args.data, name), files))
    print(f"Verified local presence of {len(files)} pinned metric files.")


if __name__ == "__main__":
    main()
