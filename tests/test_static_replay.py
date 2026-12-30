import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_static_replay_build_matches_vercel_config():
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert "scripts.static_replay" in config["buildCommand"].split()
    assert config["installCommand"] == ""

    subprocess.run([sys.executable, "-m", "scripts.static_replay"], cwd=ROOT, check=True)

    page = (ROOT / config["outputDirectory"] / "index.html").read_text(encoding="utf-8")
    assert "/*REPLAYS*/[]" not in page
    rows = json.loads((ROOT / "app/demo/replays.json").read_text(encoding="utf-8"))
    assert rows
    for row in rows:
        assert json.dumps(row["name"]) in page
