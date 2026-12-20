"""Build three portable offline replays from the frozen dev split."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pandas as pd

from app.api.analysis import snapshot
from research.experiments import incident, write_json


def main():
    data = Path("data")
    index = pd.read_parquet(data / "cases.parquet").set_index("case")
    splits = json.loads((data / "splits.json").read_text(encoding="utf-8"))
    names = {"ob": "Online Boutique", "ss": "Sock Shop", "tt": "Train Ticket"}
    fault = {"cpu": "CPU pressure", "disk": "Disk contention", "delay": "Network delay",
             "loss": "Packet loss", "mem": "Memory pressure", "socket": "Socket pressure"}
    dev = index.loc[splits["dev"]]
    replays = []
    for system, title in names.items():
        row = dev[dev.system == system].iloc[0]
        metrics, logs, traces = incident(row, data / row.name)
        signals = {"logs": logs, "traces": traces}
        replays.append({
            "id": str(uuid5(NAMESPACE_URL, f"tracepilot-dev/{row.name}")),
            "name": f"{title}: {fault[row.fault].lower()}", "system": title,
            "source": "benchmark", "fault": row.fault, "injection": int(row.inject_time),
            "modality": ["metrics", *(kind for kind, frame in signals.items() if frame is not None)],
            "payload": snapshot(metrics, row.inject_time, row.dataset, signals),
        })
    write_json(Path("app/demo/replays.json"), replays)


if __name__ == "__main__":
    main()
