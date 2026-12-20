"""Service-level metrics and paired, case-level bootstrap comparisons."""

from collections import defaultdict
import numpy as np


def summarize(rows):
    if not rows:
        return {"n": 0, "top1": None, "top3": None, "avg5": None,
                "candidate_recall_at5": None, "conditional_top1": None,
                "conditional_top3": None, "conditional_n": 0}
    hit = [row["truth"] in row["candidates"][:5] for row in rows]
    ranks = [next((i for i, service in enumerate(row["ranking"][:5], 1)
                   if service == row["truth"]), 6) for row in rows]
    n, eligible = len(rows), sum(hit)
    conditional = [rank for rank, included in zip(ranks, hit) if included]
    return {"n": n, "top1": sum(rank == 1 for rank in ranks) / n,
            "top3": sum(rank <= 3 for rank in ranks) / n,
            "avg5": sum(max(0, 6 - rank) for rank in ranks) / (5 * n),
            "candidate_recall_at5": eligible / n, "conditional_n": eligible,
            "conditional_top1": sum(rank == 1 for rank in conditional) / eligible if eligible else None,
            "conditional_top3": sum(rank <= 3 for rank in conditional) / eligible if eligible else None}


def bootstrap_intervals(rows, draws=10_000, seed=42):
    """Average runs within each case, then resample paired case outcomes."""
    by_case = defaultdict(list)
    for row in rows:
        actual = row["truth"]
        result = [int(actual in row["ranking"][:k]) for k in (1, 3)]
        base = [int(actual in row["candidates"][:k]) for k in (1, 3)]
        result.extend(score - baseline for score, baseline in zip(result[:2], base))
        by_case[row["case"]].append(result)
    if not by_case:
        return None
    matrix = np.array([np.mean(values, axis=0) for values in by_case.values()])
    rng = np.random.default_rng(seed)
    means = matrix[rng.integers(len(matrix), size=(draws, len(matrix)))].mean(axis=1)
    bounds = np.quantile(means, [0.025, 0.975], axis=0).T
    return {key: {"estimate": float(matrix[:, i].mean()), "ci95": bounds[i].tolist()}
            for i, key in enumerate(("top1", "top3", "top1_delta", "top3_delta"))}


def paired_intervals(rows, draws=10_000, seed=42):
    intervals = bootstrap_intervals(rows, draws=draws, seed=seed)
    return {key: value for key, value in intervals.items() if key.endswith("_delta")} if intervals else None


def breakdown(rows):
    result = {}
    for field in ("system", "fault", "trace_available"):
        groups = defaultdict(list)
        for row in rows:
            groups[str(row[field])].append(row)
        result[field] = {key: summarize(items) for key, items in sorted(groups.items())}
    return result
