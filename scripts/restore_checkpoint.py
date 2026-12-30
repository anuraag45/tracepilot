"""Rebuild ignored local state from the committed live checkpoints, offline.

Restores data/gemini_quota.sqlite3 and data/experiments/dev-gemini.sqlite3 from
results/live_checkpoints/. No network or LLM calls are made.

Export choice: by default the latest committed set is used (--prefix, default
dev-gemini-quota03: 900 ledger rows, 748 raw dev rows plus derived fusion rows).
Earlier sets (dev-gemini-quota01, quota02) are checked to be prefixes of the chosen
ledger (quota01 prefix of quota02 prefix of quota03) and their rows to be present
unchanged in later row sets. Nothing is counted twice and no outcome is recomputed:
rows are stored exactly as exported.

The API key is read only from LLM_API_KEY, hashed, and never printed or stored.
data/gemini_smoke.json is not written; run the real smoke separately.

Usage: LLM_API_KEY=... python -m scripts.restore_checkpoint [--data data] [--checkpoints DIR] [--prefix NAME]
Existing non-empty state is never modified: identical state is a no-op, anything else
exits non-zero.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

from research.experiments import encoded, source_digest
from research.gemini import MODEL

PREFIX = "dev-gemini-quota03"
EARLIER = ("dev-gemini-quota01", "dev-gemini-quota02")
COLUMNS = ("at", "run_id", "reserved_tokens", "input_tokens", "output_tokens", "total_tokens", "status")


def load(directory, prefix, kind):
    return json.loads((directory / f"{prefix}.{kind}.json").read_text(encoding="utf-8"))


def keyed(rows):
    return {(method, row["repetition"], row["case"]): encoded(row)
            for method, items in rows.items() for row in items}


def check_earlier(directory, prefix, requests, rows):
    """Earlier exports must be prefixes (ledger) and subsets (rows) of the chosen one."""
    chosen = keyed(rows)
    for name in EARLIER:
        if name == prefix:
            break
        path = directory / f"{name}.requests.json"
        if path.exists():
            earlier = json.loads(path.read_text(encoding="utf-8"))
            if requests[:len(earlier)] != earlier:
                raise SystemExit(f"refusing: {name} requests are not a prefix of the {prefix} ledger")
        path = directory / f"{name}.rows.json"
        if path.exists():
            earlier = keyed(json.loads(path.read_text(encoding="utf-8")))
            if any(chosen.get(key) != value for key, value in earlier.items()):
                raise SystemExit(f"refusing: {name} rows differ from the {prefix} rows")


def restore_quota(path, requests):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS attempts (at REAL NOT NULL, run_id TEXT, "
                   "reserved_tokens INTEGER, input_tokens INTEGER, output_tokens INTEGER, "
                   "total_tokens INTEGER, status TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS cooldown (id INTEGER PRIMARY KEY, until REAL)")
        db.execute("CREATE INDEX IF NOT EXISTS attempts_at ON attempts(at)")
        existing = db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        if existing:
            stored = db.execute(f"SELECT {','.join(COLUMNS)} FROM attempts ORDER BY rowid").fetchall()
            if stored != [tuple(row[name] for name in COLUMNS) for row in requests]:
                raise SystemExit(f"refusing: {path} has {existing} attempts that differ from the checkpoint "
                                 f"({len(requests)} rows)")
            return "unchanged", existing
        db.executemany(f"INSERT INTO attempts ({','.join(COLUMNS)}) VALUES ({','.join('?' * len(COLUMNS))})",
                       [tuple(row[name] for name in COLUMNS) for row in requests])
    return "restored", len(requests)


def restore_experiment(path, rows, config):
    path.parent.mkdir(parents=True, exist_ok=True)
    flat = [(method, row["repetition"], row["case"], encoded(row))
            for method, items in rows.items() for row in items]
    if len({item[:3] for item in flat}) != len(flat):
        raise SystemExit("refusing: duplicate (method, repetition, case) in checkpoint rows")
    shortlist = {}
    for method, items in rows.items():
        for row in items:
            if not method.endswith("_fusion"):
                shortlist.setdefault(row["case"], encoded([row["candidates"], row["baro_scores"]]))
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS config (content TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS rows (method TEXT, repetition INT, case_id TEXT, "
                   "content TEXT, PRIMARY KEY(method,repetition,case_id))")
        db.execute("CREATE TABLE IF NOT EXISTS shortlist (case_id TEXT PRIMARY KEY, content TEXT)")
        stored = db.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        previous = db.execute("SELECT content FROM config").fetchall()
        if stored or previous or db.execute("SELECT COUNT(*) FROM shortlist").fetchone()[0]:
            same = (stored == len(flat) and [p[0] for p in previous] == [config]
                    and set(db.execute("SELECT method, repetition, case_id, content FROM rows")) == set(flat))
            if not same:
                raise SystemExit(f"refusing: {path} already holds different state ({stored} rows)")
            return "unchanged", stored
        db.execute("INSERT INTO config VALUES (?)", (config,))
        db.executemany("INSERT INTO rows VALUES (?,?,?,?)", flat)
        db.executemany("INSERT INTO shortlist VALUES (?,?)", sorted(shortlist.items()))
    return "restored", len(flat)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--checkpoints", type=Path, default=Path("results/live_checkpoints"))
    parser.add_argument("--prefix", default=PREFIX)
    args = parser.parse_args(argv)
    key = os.environ.get("LLM_API_KEY")
    if not key:
        raise SystemExit("LLM_API_KEY is not set")
    requests = load(args.checkpoints, args.prefix, "requests")
    rows = load(args.checkpoints, args.prefix, "rows")
    check_earlier(args.checkpoints, args.prefix, requests, rows)
    config = encoded({"source": source_digest(args.data), "split": "dev", "model": MODEL,
                      "key_binding": hashlib.sha256(key.encode()).hexdigest()})
    status, count = restore_quota(args.data / "gemini_quota.sqlite3", requests)
    print(f"attempts: {status}, {count} rows")
    status, count = restore_experiment(args.data / "experiments" / "dev-gemini.sqlite3", rows, config)
    print(f"experiment rows: {status}, {count} rows")
    for method, items in rows.items():
        print(f"  {method}: {len(items)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
