"""Save cumulative, immutable dev ledger and experiment exports after a foreground chunk."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from research.experiments import write_json
from scripts.restore_checkpoint import COLUMNS, QUOTA_PREFIX, check_earlier


def export(data, directory, prefix):
    root = data / "experiments"
    with closing(sqlite3.connect(root / "dev-gemini.lock.sqlite3", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        with closing(sqlite3.connect((data / "gemini_quota.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)) as db:
            requests = [dict(zip(COLUMNS, row)) for row in db.execute(
                f"SELECT {','.join(COLUMNS)} FROM attempts ORDER BY rowid")]
        rows = defaultdict(list)
        with closing(sqlite3.connect((root / "dev-gemini.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)) as db:
            for method, content in db.execute("SELECT method,content FROM rows ORDER BY method,repetition,case_id"):
                rows[method].append(json.loads(content))
        check_earlier(directory, prefix, requests, rows)
        files = [(directory / f"{prefix}.requests.json", requests), (directory / f"{prefix}.rows.json", rows)]
        for path, value in files:
            if path.exists() and json.loads(path.read_text(encoding="utf-8")) != value:
                raise ValueError(f"Checkpoint already exists with different data: {path}")
        for path, value in files:
            if not path.exists():
                write_json(path, value)
    print(f"Archived {len(requests)} attempts and {sum(map(len, rows.values()))} rows as {prefix}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--checkpoints", type=Path, default=Path("results/live_checkpoints"))
    args = parser.parse_args()
    if not QUOTA_PREFIX.fullmatch(args.prefix):
        parser.error("Use a numbered dev-gemini-quota checkpoint prefix")
    export(args.data, args.checkpoints, args.prefix)


if __name__ == "__main__":
    main()
