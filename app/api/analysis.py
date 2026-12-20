import numpy as np

from research.evidence import make_packages
from research.experiments import baro_candidates
from research.fusion import fuse
from research.rcaeval import prepare_metrics


def snapshot(metrics, injection, dataset, signals):
    injection = int(injection)
    baseline = baro_candidates(metrics, injection, dataset)
    if not baseline:
        raise ValueError("no_rankable_metrics")
    packages = make_packages(baseline, metrics, injection, logs=signals.get("logs"),
                             traces=signals.get("traces"))
    selected = next((entry["name"] for pack in packages for entry in pack["evidence"]
                     if entry["kind"] == "metric" and entry["name"] in metrics), None)
    timeline = {"metric": selected, "injection": injection, "points": []}
    if selected:
        frame = prepare_metrics(metrics, injection)
        frame = frame.loc[np.isfinite(frame[selected]), ["time", selected]]
        positions = np.linspace(0, len(frame) - 1, min(len(frame), 150), dtype=int)
        timeline["points"] = [{"time": int(t), "value": round(float(v), 6)}
                              for t, v in frame.iloc[positions].itertuples(index=False, name=None)]
    topology = set()
    for pack in packages:
        service = pack["service"]
        for item in pack["evidence"]:
            if item["kind"] == "traces":
                topology.update((source, service) for source in item.get("upstream", []))
                topology.update((service, target) for target in item.get("downstream", []))
    return {"candidates": baseline, "ordering": fuse(packages), "packages": packages,
            "timeline": timeline, "topology": [{"source": source, "target": target}
                                               for source, target in sorted(topology)]}
