"""Fixed reciprocal-rank fusion of the B0 order and available evidence signals."""

from collections import defaultdict


def fuse(packages):
    baseline = [package["service"] for package in packages]
    scores = defaultdict(float)
    signals = {kind: {} for kind in ("metric", "logs", "traces")}
    for rank, package in enumerate(packages, 1):
        service = package["service"]
        scores[service] = 1 / (5 + rank)
        for item in package["evidence"]:
            kind = item["kind"]
            if kind == "metric":
                signal = item["anomaly_score"]
            elif kind == "logs":
                signal = max(item["error_count_delta"], 0)
            elif kind == "traces":
                signal = max(item.get("error_rate_delta", 0), 0)
            else:
                continue
            if signal > 0:
                signals[kind][service] = max(signals[kind].get(service, 0), signal)
    for values in signals.values():
        ranked = sorted(values, key=values.get, reverse=True)
        rank = 0
        previous = None
        for position, service in enumerate(ranked, 1):
            if values[service] != previous:
                rank = position
            previous = values[service]
            scores[service] += 1 / (5 + rank)
    return sorted(baseline, key=scores.get, reverse=True)
