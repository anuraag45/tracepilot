"""Verify the measured artifacts, document render, API, and preserved case split."""

import json
from pathlib import Path
import re
import subprocess
import sys

import pandas as pd

from app.api.main import app
from research.splits import split
from scripts.render_docs import spec_values


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    subprocess.run([sys.executable, "-m", "scripts.render_docs", "--check"], check=True)
    spec = Path("docs/SPEC.md").read_text(encoding="utf-8")
    methods = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
    declared = set(re.findall(r"^\| (GET|POST) \| `([^\x60]+)` \|", spec, re.MULTILINE))
    actual = {(method.upper(), endpoint) for endpoint, item in app.openapi()["paths"].items()
              for method in methods.intersection(item)}
    require(declared == actual, "API endpoints differ from SPEC")
    canonical = spec_values()
    require(app.version == canonical["version"].removeprefix("v"), "API version differs from SPEC")
    require(json_file("app/web/package.json")["version"] == app.version, "Frontend version differs from SPEC")
    require(app.title == "TracePilot" and all(
        Path(name).read_text(encoding="utf-8").splitlines()[0] == "# " + canonical["title"]
        for name in ("README.md", "PORTFOLIO_CONTEXT.md")), "Project title differs from SPEC")
    for path, date in zip(sorted(Path("dist/cie").glob("*.md")), list(canonical["schedule"].values())[:5]):
        require(date in path.read_text(encoding="utf-8"), f"Milestone date differs from SPEC: {path.name}")
    data = Path("data")
    on_disk = pd.read_parquet(data / "cases.parquet")
    splits = json_file(data / "splits.json")
    require(split(on_disk) == splits, "Frozen split differs from the pinned index")
    for field, path in (("reproduction", "results/g0_reproduction.json"),
                        ("dev", "results/dev_baselines.json"), ("dev", "results/dev_deterministic.json"),
                        ("test", "results/test_ablations.json")):
        if field == "test" and not Path(path).is_file():
            continue
        case_ids = splits[field]
        require(json_file(path)["count"] == len(case_ids), f"Count differs from split: {path}")
        require(all((data / case / "metrics.parquet").is_file() for case in case_ids),
                f"Missing metric file for split: {field}")
    require(len(list(Path("dist/cie").glob("*.md"))) == 5, "Expected every CIE milestone")
    require(len(list(Path("dist/project_report").glob("[0-9][0-9]_*.md"))) == 8, "Missing project report chapter")
    print("Document, OpenAPI, version, schedule, and measured dataset checks passed.")


if __name__ == "__main__":
    main()
