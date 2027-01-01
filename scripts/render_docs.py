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


def final_results(report, rankings):
    name = report["selected"]
    methods = report["methods"]
    live = methods[name]
    n = report["count"]
    decision = "supported" if report["h1"]["supported"] else "not supported"
    state = (f"Across {n} held-out cases, {name} ranked the true service first in "
             f"{live['aggregate']['top1']['mean']:.2%} of cases versus {methods['B0']['top1']:.2%} for BARO. "
             f"The preregistered hypothesis of improved Top-1 accuracy was {decision}.")
    rows = ["| Method | Top-1 | Top-3 | Avg@5 |",
            "| --- | ---: | ---: | ---: |"]
    for key, label in (("B0", "BARO"), ("B1", "Rule-based fusion"), (name, name)):
        record = methods[key]
        scores = [record["aggregate"][m]["mean"] if key == name else record[m]
                  for m in ("top1", "top3", "avg5")]
        rows.append(f"| {label} | " + " | ".join(f"{s:.2%}" for s in scores) + " |")
    rows.extend(["", f"Paired differences for {name} versus BARO across {n} cases "
                 "(95% intervals from 10,000 case bootstrap samples)", ""])
    for m, label in (("top1", "Top-1"), ("top3", "Top-3"), ("avg5", "Avg@5")):
        delta = live["paired_vs_b0"][m + "_delta"]
        lo, hi = delta["ci95"]
        rows.append(f"- {label} {delta['estimate'] * 100:+.2f} percentage points "
                    f"[{lo * 100:+.2f}, {hi * 100:+.2f}].")
    test = report["mcnemar"]
    quota = report["quota"]
    rows.extend(["", f"{name} corrected {test['wins']} BARO Top-1 misses and lost {test['losses']} "
                 f"previously correct cases (exact two-sided McNemar p = {test['exact_p_two_sided']:.6g}).",
                 "", f"The free-tier run used {quota['generation_requests']} attempts for {n} responses "
                 f"at ${live['cost_per_case_usd']:.2f} per case. Mean generation time including waits was "
                 f"{live['mean_latency_ms'] / 1000:.2f} s. Invalid output rate was "
                 f"{live['invalid_output_rate']:.2%} and citation validity was "
                 f"{live['citation_validity_rate']:.2%} (n={n}). Citation checks verify references. "
                 "They cannot establish causality."])
    eligible = live["per_repetition"][0]
    rows.extend(["", f"The true service appeared in {eligible['conditional_n']} of {n} shortlists "
                 f"({eligible['candidate_recall_at5']:.2%}). Within those shortlists, {name} achieved "
                 f"{eligible['conditional_top1']:.2%} Top-1 and {eligible['conditional_top3']:.2%} Top-3."])
    groups = ["### Top-1 by subgroup", "",
              "| Group | Cases | BARO | Rule-based | " + name + " |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for field in ("system", "fault", "trace_available"):
        for group, info in live["breakdown"][field].items():
            label = group if field != "trace_available" else ("With traces" if group == "True" else "Without traces")
            scores = [methods[k]["breakdown"][field][group]["top1"] for k in ("B0", "B1", name)]
            groups.append(f"| {label} | {info['n']} | " + " | ".join(f"{s:.2%}" for s in scores) + " |")
    groups.extend(["", "These overlapping subgroups describe the same cases. Trace availability varies by "
                   "system, so these differences cannot isolate the effect of traces.",
                   "", f"Recorded usage was {quota['input_tokens']:,} input and {quota['output_tokens']:,} "
                   "output tokens. Failed requests may lack token metadata."])
    misses = [r for r in rankings[name] if r["truth"] not in r["ranking"][:1]]
    absent = sum(r["truth"] not in r["candidates"] for r in misses)
    fallback = sum(bool(r["fallback"]) and r["truth"] in r["candidates"] for r in misses)
    failure = (f"Across {n} cases, {len(misses)} missed Top-1. Of these, {absent} lacked the true service "
               f"in the shortlist, {fallback} used fallback with the truth present, and "
               f"{len(misses) - absent - fallback} ranked another service first. "
               f"The review sample contains {min(30, len(misses))} cases.")
    return {"evaluation_state": state, "test_summary": "\n".join(rows), "test_groups": "\n".join(groups),
            "failure_summary": failure}



def context():
    values = {path.stem: read_json(path) for path in Path("results").glob("*.json")}
    canonical = spec_values()
    canonical["env_names"] = ", ".join(f"`{key}`" for key in settings())
    effects = values["dev_effects"]
    paired = effects["paired"]
    canonical["dev_interpretation"] = (
        f"On {effects['n']} dev cases, rule-based fusion showed no measurable benefit. "
        f"Top-1 changed by {effects['top1_net_cases']:+d} case and "
        f"{format_value(paired['top1_delta']['estimate'], 'pp')} "
        f"(95% paired interval, n={effects['n']}, {format_value(paired['top1_delta']['ci95'], 'ci')}). "
        f"Top-3 changed by {effects['top3_net_cases']:+d} cases and "
        f"{format_value(paired['top3_delta']['estimate'], 'pp')} "
        f"(95% paired interval, n={effects['n']}, {format_value(paired['top3_delta']['ci95'], 'ci')}). "
        f"Candidate Recall@5 changed by {effects['candidate_recall_net_cases']} cases. "
        f"Avg@5 changed by {format_value(paired['avg5_delta']['estimate'], 'pp')} "
        f"(95% paired interval, n={effects['n']}, {format_value(paired['avg5_delta']['ci95'], 'ci')})."
    )
    baseline = values["dev_baselines"]
    table = ["| Method | Run outcome | Scored / dev cases | Other recorded outcomes |",
             "| --- | --- | ---: | --- |"]
    for name, info in baseline["methods"].items():
        other = ", ".join(f"{key}: {count}" for key, count in info["outcomes"].items() if key != "ok")
        state = "unavailable" if info["outcomes"].get("unavailable") else info["process"]
        table.append(f"| {name} | {state} | {info['coverage']} / {baseline['count']} | {other or 'â€”'} |")
    table.append("")
    table.append("Earlier run outcomes with recorded errors or unavailability:")
    for path in sorted(Path("results/baseline_runs").glob("*.json")):
        run = read_json(path)
        events = []
        for name, info in run["methods"].items():
            for key, count in info["outcomes"].items():
                if key in {"error", "unavailable"}:
                    events.append(f"{name}: {key} ({count})")
        if events:
            table.append(f"- Run `{run['run_id']}`: " + ", ".join(events) + ".")
    canonical["baseline_inventory"] = "\n".join(table)
    failures = values["failure_analysis"]
    attempts = failures["attempts"]
    errors = failures["error_counts"]["503"]
    canonical["transport"] = (
        f"The dev checkpoint contains {failures['responses']:,} of {failures['planned']:,} planned responses. "
        f"HTTP 503 affected {errors} requests ({errors / attempts:.2%}, n={attempts} dev attempts). "
        f"Retries recovered {failures['recovered_attempts']} failed attempts across all error types. "
        "This is a request-level snapshot. Failed requests do not count as incorrect rankings."
    )
    later = values.get("llm_progress", {}).get("quota", {}).get("requests_with_token_usage", 0)
    if later > failures["responses"]:
        canonical["transport"] += (
            f" These figures are stale: results/llm_progress.json later records {later:,} of "
            f"{failures['planned']:,} responses, and the failure ledger was not regenerated because it "
            "needs the original checkpoint insertion order.")
    current = values.get("test_ablations")
    canonical["evaluation_state"] = ("The frozen held-out Gemini experiment is complete."
                                     if current and current.get("complete") else
                                     "Held-out evaluation is incomplete. H1 remains untested."
                                     if current else
                                     "Held-out evaluation has not started. H1 remains untested.")
    canonical["test_summary"] = "Held-out metrics are pending."
    if current and current.get("complete"):
        canonical.update(final_results(current, values["test_live_rows"]))
        table = ["| Development method | Top-1 | Top-3 | Avg@5 |", "| --- | ---: | ---: | ---: |"]
        for method, summary in sorted(values["dev_ablations"]["methods"].items()):
            if not method.startswith("M"):
                continue
            scores = [summary["aggregate"][m] for m in ("top1", "top3", "avg5")]
            table.append(f"| {method} | " + " | ".join(
                f"{v['mean']:.2%} ± {v['std']:.2%}" for v in scores) + " |")
        canonical["dev_live_table"] = "\n".join(table)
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
        parents = []
        parts = match[1].split(".")
        for part in parts:
            parents.append(value)
            value = value[part]
        formatted = format_value(value, match[2])
        if match[2] == "pct" and value is not None:
            if parts[0] == "coverage":
                return f"{formatted} (n={values['coverage']['lines_valid']} lines)"
            field = "conditional_n" if parts[-1].startswith("conditional_") else "n"
            n = next((parent[field] for parent in reversed(parents) if field in parent), None)
            if n is None:
                n = next((parent["count"] for parent in reversed(parents) if "count" in parent), None)
            if n is None:
                raise ValueError(f"No denominator for percentage {match[1]}")
            return f"{formatted} (n={n})"
        return formatted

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
                raise SystemExit(f"Stale or missing document: {target} (run `make render` first)")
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
