"""Render reproducible documents from measured JSON and the canonical specification."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

TOKEN = re.compile(r"\{\{res\.([A-Za-z0-9_.]+)(?:\|(pct|pp|ci))?\}\}")
MILESTONES = (
    ("pre_project", "Pre-project discussion"), ("problem", "Problem investigation"),
    ("progress_1", "Progress report 1"), ("progress_2", "Progress report 2"),
    ("initial", "Initial project file"), ("ese", "ESE exhibition"),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def settings():
    return [line.split("=", 1)[0] for line in Path(".env.example").read_text().splitlines()
            if re.match(r"^[A-Z_]+=", line)]


def spec_values():
    spec = Path("docs/SPEC.md").read_text(encoding="utf-8")
    title = spec.splitlines()[0].removeprefix("# ")
    version = re.search(r"\*\*Version:\*\* (\S+)", spec).group(1)
    year = re.search(r"Date in (\d{4})", spec).group(1)
    schedule = {}
    for key, title_in_schedule in MILESTONES:
        match = re.search(rf"^\| {re.escape(title_in_schedule)} \| (.+?) \|$", spec, re.MULTILINE)
        schedule[key] = f"{match.group(1)} {year}"
    return {"title": title, "version": version, "schedule": schedule}


def context():
    values = {path.stem: read_json(path) for path in Path("results").glob("*.json")}
    canonical = spec_values()
    canonical["env_names"] = ", ".join(f"`{key}`" for key in settings())
    current = values.get("test_ablations")
    canonical["evaluation_state"] = ("The frozen held-out Gemini experiment is complete."
                                     if current and current.get("complete") else
                                     "The held-out Gemini evaluation is pending. H1 remains untested.")
    canonical["test_summary"] = "Held-out metrics are pending."
    if current and current.get("complete"):
        rows = []
        for name, item in current["methods"].items():
            metrics = item.get("aggregate", {})
            first = metrics.get("top1", {}).get("mean", item.get("top1"))
            third = metrics.get("top3", {}).get("mean", item.get("top3"))
            rows.append(f"- {name}: Top-1 {format_value(first, 'pct')}, Top-3 {format_value(third, 'pct')}.")
        canonical["test_summary"] = "\n".join(rows)
    values["document_data"] = canonical
    return values


def format_value(value, conversion):
    if value is None:
        return "pending"
    if conversion == "pct":
        return f"{100 * value:.2f}%"
    if conversion == "pp":
        return f"{100 * value:+.2f} percentage points"
    if conversion == "ci":
        return f"[{100 * value[0]:+.2f}, {100 * value[1]:+.2f}] percentage points"
    return str(value)


def render(source, values):
    def replace(match):
        value = values
        for part in match[1].split("."):
            value = value[part]
        return format_value(value, match[2])

    result = TOKEN.sub(replace, source)
    if "{{" in result or "}}" in result:
        raise ValueError("Unresolved document placeholder")
    return result


def destinations():
    for path in sorted(Path("docs/templates").glob("*.md")):
        yield path, Path(path.name)
    for folder in ("cie", "project_report"):
        for path in sorted((Path("docs") / folder).glob("*.md")):
            yield path, Path("dist", folder, path.name)
    for name in ("academic_index", "failure_taxonomy", "viva_qa", "poster", "demo_script", "HUMAN_TODO"):
        yield Path("docs", name + ".md"), Path("dist", name + ".md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    values = context()
    metadata = Path("results/document_data.json")
    canonical = json.dumps(values["document_data"], ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if metadata.read_text(encoding="utf-8") != canonical:
            raise SystemExit("Document metadata differs from SPEC or the environment template")
    else:
        metadata.write_text(canonical, encoding="utf-8", newline="\n")
    for source, target in destinations():
        output = render(source.read_text(encoding="utf-8"), values)
        if args.check:
            if not target.is_file() or target.read_text(encoding="utf-8") != output:
                raise SystemExit(f"Stale or missing document: {target}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(output, encoding="utf-8", newline="\n")
            if target.parts[0] == "dist" and shutil.which("pandoc"):
                subprocess.run(["pandoc", str(target), "-o", str(target.with_suffix(".docx"))], check=True)
    if not args.check:
        Path("dist/project_report").mkdir(parents=True, exist_ok=True)
        shutil.copyfile("docs/project_report/references.bib", "dist/project_report/references.bib")


if __name__ == "__main__":
    main()
