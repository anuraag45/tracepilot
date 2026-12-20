"""Isolated RCAEval baseline worker. The parent owns wall-clock limits."""

import argparse
from argparse import Namespace
from contextlib import redirect_stderr
from importlib import import_module
from io import StringIO
import hashlib
import json
import os
from pathlib import Path
import random
import time

import numpy as np
import pandas as pd
from RCAEval.benchmark.scoring import service_ranks
from RCAEval.benchmark.sli import sli_for_method

from research.rcaeval import WINDOW_MINUTES, prepare_metrics

METHODS = {
    "baro": ("baro", "metrics"),
    "causalrca": ("causalrca", "metrics"),
    "circa": ("circa", "metrics"),
    "e_diagnosis": ("__init__", "metrics"),
    "easyrca": ("easyrca", "metrics"),
    "microcause": ("microcause", "metrics"),
    "mscred": ("mscred", "metrics"),
    "rcd": ("rcd", "metrics"),
    "run": ("run", "metrics"),
    "microrank": ("microrank", "traces"),
    "tracerca": ("tracerca", "traces"),
    "pdiagnose": ("pdiagnose", "multi"),
    "mmbaro": ("baro", "multi"),
    "mmcirca": ("circa", "multi"),
    "mmrcd": ("mmrcd", "multi"),
}


def window_low_frequency(frame, injection):
    count = WINDOW_MINUTES * 4 // 2
    before = frame[frame.time < injection].tail(count)
    after = frame[frame.time >= injection].head(count)
    return pd.concat([before, after], ignore_index=True)


def save_parquet(frame, destination):
    temporary = destination.with_suffix(f".{os.getpid()}.tmp")
    frame.to_parquet(temporary)
    temporary.replace(destination)


def multi_source(data, directory, injection, has_traces):
    from RCAEval.convert.common import to_unix_ns
    from RCAEval.convert.derive import log_series, trace_series

    log_file = directory / "logts-nanoseconds.parquet"
    err_file = directory / "tracets_err.parquet"
    lat_file = directory / "tracets_lat.parquet"
    if not log_file.exists():
        raw_logs = pd.read_parquet(directory / "logs.parquet")
        raw_logs["timestamp"] = to_unix_ns(raw_logs["timestamp"])
        logs, _, _ = log_series(raw_logs)
        save_parquet(logs, log_file)
    if has_traces and not (err_file.exists() and lat_file.exists()):
        errors, latency = trace_series(pd.read_parquet(directory / "traces.parquet"), injection)
        save_parquet(errors, err_file)
        save_parquet(latency, lat_file)
    return {
        "metric": data,
        "logts": window_low_frequency(pd.read_parquet(log_file), injection),
        "tracets_err": window_low_frequency(pd.read_parquet(err_file), injection)
        if has_traces else pd.DataFrame(),
        "tracets_lat": window_low_frequency(pd.read_parquet(lat_file), injection)
        if has_traces else pd.DataFrame(),
    }


def rank_case(method, modality, function, case_name, case, root):
    directory = root / case_name
    dataset = case.dataset.lower()
    injection = int(case.inject_time)
    metric_path = directory / "metrics.parquet"
    start = time.monotonic()
    if modality == "traces":
        if not case.has_traces:
            return {"status": "missing_modality"}
        data = pd.read_parquet(directory / "traces.parquet")
        sli = None
        n_metrics = None
        injection *= 1_000_000
    else:
        data = prepare_metrics(pd.read_parquet(metric_path), injection)
        n_metrics = len(data.columns) - 1
        sli = sli_for_method(method, case.dataset, data.columns)
        if modality == "multi":
            data = multi_source(data, directory, injection, case.has_traces)
    # RUN expects a relative CSV path for its upstream pruning code.
    run_arguments = None
    if method == "run":
        csv_path = directory / "run_input.csv"
        if not csv_path.is_file():
            pd.read_parquet(metric_path).to_csv(csv_path, index=False)
        run_arguments = Namespace(root_path=str(root.resolve()), data_path=f"{case_name}/run_input.csv")
    # Seed stochastic baselines per case, independently of scheduling.
    seed = int.from_bytes(hashlib.sha256(case_name.encode()).digest()[:4], "big")
    random.seed(seed)
    np.random.seed(seed)
    if method in {"causalrca", "mscred", "run"}:
        import torch
        torch.manual_seed(seed)
    diagnostics = StringIO()
    with redirect_stderr(diagnostics):
        result = function(data, injection, dataset=dataset, sli=sli, n_iter=n_metrics,
                          verbose=False, dk_select_useful=False, args=run_arguments)
    if "returning the unranked column order" in diagnostics.getvalue():
        return {"status": "upstream_fallback"}
    ranking = [node.entity for node in service_ranks(result["ranks"])]
    return {"status": "ok", "ranking": ranking, "seconds": time.monotonic() - start}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=METHODS)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--rows", type=Path, required=True)
    args = parser.parse_args()
    module, modality = METHODS[args.method]
    path = "RCAEval.e2e" if module == "__init__" else f"RCAEval.e2e.{module}"
    index = pd.read_parquet(args.data / "cases.parquet").set_index("case")
    splits = json.loads((args.data / "splits.json").read_text(encoding="utf-8"))
    with args.rows.open("w", encoding="utf-8", newline="\n") as stream:
        try:
            function = getattr(import_module(path), args.method)
        except (ImportError, AttributeError) as error:
            stream.write(json.dumps({"status": "unavailable", "error": str(error)[:200]}) + "\n")
            return
        for case_name, case in index.loc[splits["dev"]].iterrows():
            try:
                row = rank_case(args.method, modality, function, case_name, case, args.data)
            except Exception as error:
                row = {"status": "error", "error_type": type(error).__name__,
                       "error": str(error)[:200]}
            stream.write(json.dumps({"case": case_name, **row}) + "\n")
            stream.flush()


if __name__ == "__main__":
    main()
