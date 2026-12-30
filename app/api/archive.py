"""Validate a local RCAEval case archive without extracting paths to disk."""

from io import BytesIO
from pathlib import PurePosixPath
import stat
from zipfile import BadZipFile, ZipFile

import numpy as np
import pandas as pd
from pyarrow.parquet import ParquetFile

METRIC_FILES = {"metrics.parquet", "data.csv", "metrics.csv", "metrics.json"}
SIGNALS = {"logs": {"logs.parquet", "logs.csv"}, "traces": {"traces.parquet", "traces.csv"}}
ALLOWED = METRIC_FILES | set.union(*SIGNALS.values()) | {
    "inject_time.txt", "root_cause.txt", "logts.csv", "tracets_err.csv", "tracets_lat.csv",
}
COLUMNS = {
    "logs": {"timestamp", "container_name", "message"},
    "traces": {"traceID", "spanID", "parentSpanID", "serviceName", "startTime", "duration", "statusCode"},
}


class InvalidArchive(ValueError):
    pass


def parse_frame(archive, member):
    with archive.open(member) as source:
        suffix = PurePosixPath(member.filename).suffix
        if suffix == ".csv":
            return pd.read_csv(source, low_memory=False)
        if suffix == ".json":
            return pd.read_json(source)
        parquet = ParquetFile(BytesIO(source.read()))
        meta = parquet.metadata
        if meta.num_rows > 1_600_000 or meta.num_columns > 600 or meta.num_row_groups > 2000:
            raise InvalidArchive("parquet_expansion_limit")
        if sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups)) > 150 * 1024**2:
            raise InvalidArchive("parquet_expansion_limit")
        return parquet.read().to_pandas()


def load_archive(source, compressed_limit):
    try:
        with ZipFile(source) as archive:
            entries = archive.infolist()
            if (not entries or len(entries) > 20
                    or sum(item.file_size for item in entries) > min(compressed_limit * 4, 150 * 1024 ** 2)):
                raise InvalidArchive("archive_expansion_limit")
            members = {}
            parents = set()
            for member in entries:
                path = PurePosixPath(member.filename)
                if (path.is_absolute() or ":" in member.filename or "\\" in member.orig_filename
                        or ".." in path.parts or stat.S_ISLNK(member.external_attr >> 16)
                        or member.flag_bits & 1):
                    raise InvalidArchive("unsafe_archive_path")
                if member.is_dir():
                    continue
                parents.add(path.parent)
                if path.name not in ALLOWED or path.name in members:
                    raise InvalidArchive("unexpected_archive_entry")
                members[path.name] = member
            metrics = METRIC_FILES & members.keys()
            if len(parents) != 1 or len(metrics) != 1 or "inject_time.txt" not in members:
                raise InvalidArchive("archive_requires_one_case")
            with archive.open(members["inject_time.txt"]) as stream:
                stamp = stream.read(32).strip()
            if not stamp.isdigit() or not 0 < int(stamp) < 2**31:
                raise InvalidArchive("invalid_injection_timestamp")
            injection = int(stamp)
            metric = parse_frame(archive, members[next(iter(metrics))])
            if ("time" not in metric or not 2 <= metric.shape[1] <= 600
                    or not 2 <= len(metric) <= 20_000):
                raise InvalidArchive("invalid_metrics_shape")
            metric = metric.apply(pd.to_numeric, errors="raise")
            if (not np.isfinite(metric.time).all() or metric.time.duplicated().any()
                    or not metric.time.min() < injection <= metric.time.max()):
                raise InvalidArchive("invalid_metric_timestamps")
            metric = metric.sort_values("time", ignore_index=True)
            output = {}
            for signal, names in SIGNALS.items():
                selected = names & members.keys()
                if len(selected) > 1:
                    raise InvalidArchive("duplicate_signal_format")
                if selected:
                    frame = parse_frame(archive, members[next(iter(selected))])
                    if not COLUMNS[signal] <= set(frame.columns) or len(frame) > 1_600_000:
                        raise InvalidArchive(f"invalid_{signal}_schema")
                    if signal == "traces":
                        for column in ("startTime", "duration", "statusCode"):
                            frame[column] = pd.to_numeric(frame[column], errors="raise")
                    output[signal] = frame
            return injection, metric, output
    except InvalidArchive:
        raise
    except (BadZipFile, ValueError, TypeError, KeyError, OSError, RuntimeError, NotImplementedError):
        raise InvalidArchive("invalid_archive") from None
