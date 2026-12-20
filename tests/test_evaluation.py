from research.evaluation import mcnemar, paired_intervals, summarize


def test_retrieval_and_conditioning_have_distinct_denominators():
    rows = [
        {"case": "a", "truth": "x", "candidates": ["y", "x"], "ranking": ["x", "y"]},
        {"case": "b", "truth": "x", "candidates": ["z"], "ranking": ["z"]},
    ]
    scores = summarize(rows)
    assert scores["candidate_recall_at5"] == 0.5
    assert scores["top1"] == 0.5
    assert scores["conditional_top1"] == 1
    assert scores["conditional_n"] == 1
    intervals = paired_intervals(rows, draws=1000)
    assert intervals["top1_delta"]["estimate"] == 0.5
    assert intervals["top3_delta"]["ci95"] == [0, 0]


def test_repeated_calls_are_paired_by_case():
    rows = [
        {"case": "a", "truth": "x", "candidates": ["y", "x"], "ranking": ["x", "y"]},
        {"case": "a", "truth": "x", "candidates": ["y", "x"], "ranking": ["y", "x"]},
        {"case": "b", "truth": "z", "candidates": ["q"], "ranking": ["q"]},
    ]
    assert paired_intervals(rows, draws=300)["top1_delta"]["estimate"] == 0.25


def test_paired_avg5_and_exact_mcnemar():
    rows = [
        {"case": "a", "truth": "x", "candidates": ["y", "x"], "ranking": ["x", "y"]},
        {"case": "b", "truth": "y", "candidates": ["x", "y"], "ranking": ["y", "x"]},
        {"case": "c", "truth": "x", "candidates": ["x", "y"], "ranking": ["y", "x"]},
    ]
    result = mcnemar(rows)
    assert result["wins"] == 2 and result["losses"] == 1
    assert result["exact_p_two_sided"] == 1
    assert abs(paired_intervals(rows, draws=500)["avg5_delta"]["estimate"] - 1 / 15) < 1e-12
