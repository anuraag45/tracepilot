from contextlib import closing
import hashlib
import json
import sqlite3

import pytest

from research.experiments import encoded, source_digest
from research.gemini import Gemini, MODEL
from scripts.export_dev_checkpoint import export
from scripts import restore_checkpoint as restore


def request(index):
    return {"at": 1000.0 + index, "run_id": "r", "status": "ok", "reserved_tokens": 10,
            "input_tokens": 3, "output_tokens": 2, "total_tokens": 5}


def row(case, repetition, method):
    return {"case": case, "repetition": repetition, "candidates": [f"{case}-a", f"{case}-b"],
            "baro_scores": [0.5, 0.25], "ranking": [method]}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    checkpoints, data = tmp_path / "cp", tmp_path / "data"
    checkpoints.mkdir()
    data.mkdir()
    (data / "splits.json").write_text("{}", encoding="utf-8")
    requests = [request(i) for i in range(5)]
    rows = {"M1": [row("c1", 1, "M1"), row("c2", 1, "M1"), row("c3", 1, "M1")],
            "M1_fusion": [row("c1", 1, "f")]}
    early = {"M1": rows["M1"][:1]}
    middle = {"M1": rows["M1"][:2]}
    for name, part, part_rows in (("quota01", requests[:2], early), ("quota02", requests[:4], middle),
                                  ("quota03", requests, rows)):
        (checkpoints / f"dev-gemini-{name}.requests.json").write_text(json.dumps(part), encoding="utf-8")
        (checkpoints / f"dev-gemini-{name}.rows.json").write_text(json.dumps(part_rows), encoding="utf-8")
    monkeypatch.setenv("LLM_API_KEY", "fixture-key")
    return ["--data", str(data), "--checkpoints", str(checkpoints)], data, requests, rows


def test_restores_quota_and_experiment(setup, capsys):
    argv, data, requests, rows = setup
    assert restore.main(argv) == 0
    output = capsys.readouterr().out
    assert "fixture-key" not in output and "M1: 3" in output
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*), SUM(total_tokens) FROM attempts").fetchone() == (5, 25)
        assert db.execute("SELECT COUNT(*) FROM cooldown").fetchone() == (0,)
    client = Gemini(data / "gemini_quota.sqlite3", {
        "LLM_PROVIDER": "gemini", "LLM_MODEL": MODEL, "LLM_API_KEY": "fixture-key",
        "LLM_BUDGET_USD": "0", "GEMINI_FREE_TIER_ONLY": "true",
        "GEMINI_REQUESTS_PER_MINUTE": "3", "GEMINI_REQUESTS_PER_DAY": "2"}, run_id="x")
    assert client.path.exists()
    with closing(sqlite3.connect(data / "experiments" / "dev-gemini.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM rows WHERE method='M1'").fetchone() == (3,)
        assert db.execute("SELECT content FROM rows WHERE method='M1' AND case_id='c2'").fetchone()[0] \
            == encoded(rows["M1"][1])
        assert db.execute("SELECT content FROM shortlist WHERE case_id='c1'").fetchone()[0] \
            == encoded([["c1-a", "c1-b"], [0.5, 0.25]])
        assert db.execute("SELECT COUNT(*) FROM shortlist").fetchone() == (3,)
        assert db.execute("SELECT content FROM config").fetchone()[0] == encoded({
            "source": source_digest(data), "split": "dev", "model": MODEL,
            "key_binding": hashlib.sha256(b"fixture-key").hexdigest()})
    assert not (data / "gemini_smoke.json").exists()


def test_rerun_is_idempotent(setup):
    argv, data, _, _ = setup
    restore.main(argv)
    restore.main(argv)
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM attempts").fetchone() == (5,)


def test_smoke_only_digest_migration_preserves_checkpoint(setup, monkeypatch, capsys):
    argv, data, _, _ = setup
    monkeypatch.setattr(restore, "source_digest", lambda _: restore.PREVIOUS_SOURCE)
    restore.main(argv)
    monkeypatch.setattr(restore, "source_digest", lambda _: restore.SMOKE_ONLY_SOURCE)
    restore.main(argv)
    assert "attempts: unchanged, 5 rows" in capsys.readouterr().out
    with closing(sqlite3.connect(data / "experiments" / "dev-gemini.sqlite3")) as db:
        stored = json.loads(db.execute("SELECT content FROM config").fetchone()[0])
        assert stored["source"] == restore.SMOKE_ONLY_SOURCE
        assert db.execute("SELECT COUNT(*) FROM rows").fetchone() == (4,)


def test_refuses_different_existing_state(setup):
    argv, data, _, _ = setup
    restore.main(argv)
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db, db:
        db.execute("INSERT INTO attempts (at) VALUES (1)")
    with pytest.raises(SystemExit):
        restore.main(argv)
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM attempts").fetchone() == (6,)


def test_requires_key(setup, monkeypatch):
    argv, data, _, _ = setup
    monkeypatch.delenv("LLM_API_KEY")
    with pytest.raises(SystemExit, match="LLM_API_KEY"):
        restore.main(argv)
    assert not data.joinpath("gemini_quota.sqlite3").exists()


def test_rejects_non_prefix_earlier_ledger(setup):
    argv, data, _, _ = setup
    path = data.parent / "cp" / "dev-gemini-quota02.requests.json"
    path.write_text(json.dumps([request(9)]), encoding="utf-8")
    with pytest.raises(SystemExit, match="prefix"):
        restore.main(argv)
    assert not data.joinpath("gemini_quota.sqlite3").exists()


def test_rejects_earlier_rows_that_differ(setup):
    argv, data, _, _ = setup
    path = data.parent / "cp" / "dev-gemini-quota01.rows.json"
    path.write_text(json.dumps({"M1": [row("c1", 1, "other")]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="rows differ"):
        restore.main(argv)


def test_prefix_option_selects_older_set(setup, capsys):
    argv, data, _, _ = setup
    assert restore.main(argv + ["--prefix", "dev-gemini-quota02"]) == 0
    assert "attempts: restored, 4 rows" in capsys.readouterr().out
    with closing(sqlite3.connect(data / "experiments" / "dev-gemini.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM rows").fetchone() == (2,)


def test_refuses_same_count_different_ledger_content(setup):
    argv, data, _, _ = setup
    restore.main(argv)
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db, db:
        db.execute("UPDATE attempts SET status='error' WHERE rowid=3")
    with pytest.raises(SystemExit, match="differ"):
        restore.main(argv)


def test_export_keeps_failed_attempts_and_immutable_prior_archives(setup):
    argv, data, requests, rows = setup
    restore.main(argv)
    with closing(sqlite3.connect(data / "gemini_quota.sqlite3")) as db, db:
        db.execute("INSERT INTO attempts (at,run_id,status) VALUES (1005,'r','gemini_http_503')")
    directory = data.parent / "cp"
    export(data, directory, "dev-gemini-quota04")
    export(data, directory, "dev-gemini-quota04")
    ledger = restore.load(directory, "dev-gemini-quota04", "requests")
    assert ledger[:-1] == requests and ledger[-1]["status"] == "gemini_http_503"
    assert restore.load(directory, "dev-gemini-quota04", "rows") == rows
    with pytest.raises(ValueError, match="different data"):
        export(data, directory, "dev-gemini-quota03")
