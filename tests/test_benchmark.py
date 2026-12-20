from collections import Counter

import pandas as pd

from research.bench import score
from research.rcaeval import prepare_metrics
from research.splits import split


def test_split_is_seeded_disjoint_and_stratified():
    rows = [
        {"case": f"{system}-{fault}-{i}", "suite": "RE2",
         "dataset": f"RE2-{system.upper()}", "system": system, "fault": fault}
        for system in ("ob", "ss", "tt")
        for fault in ("cpu", "disk")
        for i in range(15)
    ]
    index = pd.DataFrame(rows)
    result = split(index)
    assert result == split(index.sample(frac=1, random_state=1))
    assert len(result["dev"]) == 23
    assert len(result["test"]) == 52
    assert len(result["reproduction"]) == 15
    boundaries = [set(result[key]) for key in ("dev", "test", "reproduction")]
    assert sum(map(len, boundaries)) == len(set.union(*boundaries))
    assert set.union(*boundaries) == set(index.case)
    strata = Counter(case.rsplit("-", 1)[0] for case in result["dev"])
    assert len(strata) == 5
    assert set(strata.values()) == {4, 5}


def test_metrics_remove_legacy_columns_and_keep_both_sides():
    source = pd.DataFrame({
        "time": [10, 11, 12, 13], "time.1": [10, 11, 12, 13],
        "svc_latency-50": [1, 1, 1, 1], "svc_latency-90": [2, None, 4, 5],
    })
    result = prepare_metrics(source, 12)
    assert result.columns.tolist() == ["time", "svc_latency"]
    assert result.svc_latency.tolist() == [2, 2, 4, 5]


def test_service_cutoffs_use_upstream_evaluator():
    rows = [{"case": "a", "ranking": ["x", "y"]}, {"case": "b", "ranking": ["x", "y"]}]
    assert score(rows, {"a": "x", "b": "y"}) == {
        "top1": 0.5, "top3": 1.0, "avg5": 0.9, "retrieval_at5": 1.0,
    }
