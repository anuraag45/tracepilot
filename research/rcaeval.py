"""Adapter for the pinned RCAEval implementation and paper-compatible preprocessing."""

import numpy as np
import pandas as pd

UPSTREAM_REVISION = "3c3e25f3f50a511beb777117b63ead4acb8fdf5a"
WINDOW_MINUTES = 20


def prepare_metrics(data: pd.DataFrame, injection_time: int) -> pd.DataFrame:
    data = data.drop(columns="time.1", errors="ignore")
    data = data.loc[:, ~data.columns.str.endswith("_latency-50")]
    data = data.replace([np.inf, -np.inf], np.nan).ffill().fillna(0)
    window = WINDOW_MINUTES * 60 // 2
    pre = data[data["time"] < injection_time].tail(window)
    post = data[data["time"] >= injection_time].head(window)
    if pre.empty or post.empty:
        raise ValueError("Metrics must contain observations before and after injection")
    windowed = pd.concat([pre, post], ignore_index=True)
    names = {name: name.replace("_latency-90", "_latency") for name in windowed
             if name.endswith("_latency-90")}
    return windowed.rename(columns=names)
