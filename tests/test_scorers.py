import pytest

from pm_bench.parse import extract_json
from pm_bench.scorers import (
    f1,
    is_verbatim,
    kendall_tau,
    score_choice_quotes,
    score_labels,
    score_numeric,
    score_ranking,
    score_subset,
    to_number,
)

LAB = {"kind": "labels", "labels": ["a", "b", "c"], "gold": {"labels": ["a", "b"]}}


def test_f1_exact():
    assert f1({"a"}, {"a"}) == 1.0


def test_f1_both_empty_is_perfect():
    assert f1(set(), set()) == 1.0


def test_f1_partial():
    assert f1({"a", "c"}, {"a", "b"}) == pytest.approx(0.5)


def test_labels_normalises_case_and_underscores():
    t = {"kind": "labels", "labels": ["no-risks"], "gold": {"labels": ["no-risks"]}}
    assert score_labels(t, {"issues": ["No_Risks"]}).value == 1.0


def test_labels_ignores_unknown_labels():
    s = score_labels(LAB, {"issues": ["a", "b", "zzz"]})
    assert s.value == 1.0 and "unknown" in s.detail


def test_labels_clean_requirement_empty_answer():
    t = {"kind": "labels", "labels": ["a"], "gold": {"labels": []}}
    assert score_labels(t, {"issues": []}).value == 1.0
    assert score_labels(t, {"issues": ["a"]}).value == 0.0


def test_labels_rubric_weight():
    t = dict(LAB, rubric={"field": "top_fix", "keywords": ["baseline"]})
    assert score_labels(t, {"issues": ["a", "b"], "top_fix": "nope"}).value == pytest.approx(0.8)
    assert score_labels(t, {"issues": ["a", "b"], "top_fix": "Add a Baseline"}).passed


def test_none_answer_scores_zero():
    assert score_labels(LAB, None).value == 0


def test_kendall_perfect_and_reversed():
    assert kendall_tau(["A", "B", "C"], ["A", "B", "C"]) == 1.0
    assert kendall_tau(["C", "B", "A"], ["A", "B", "C"]) == -1.0


def test_kendall_missing_items_go_last():
    assert kendall_tau(["A"], ["A", "B", "C"]) == 1.0


def test_ranking_scores():
    t = {"kind": "ranking", "gold": {"ranking": ["A", "B", "C"]}}
    assert score_ranking(t, {"ranking": ["a", "b", "c"]}).passed
    assert score_ranking(t, {"ranking": ["C", "B", "A"]}).value == 0.0
    assert score_ranking(t, {"ranking": []}).value == 0.0


def test_subset_jaccard_and_capacity():
    t = {"kind": "subset", "gold": {"selected": ["A", "B"]}, "capacity": 3,
         "efforts": {"A": 1, "B": 2, "C": 3}}
    assert score_subset(t, {"selected": ["A", "B"]}).passed
    assert score_subset(t, {"selected": ["A"]}).value == pytest.approx(0.5)
    assert score_subset(t, {"selected": ["B", "C"]}).detail == "over capacity"


def test_verbatim_tolerates_curly_quotes_and_case():
    src = ["It's way too expensive for us."]
    assert is_verbatim("it’s WAY too expensive", src)
    assert not is_verbatim("too pricey for us", src)


def test_verbatim_rejects_tiny_quotes():
    assert not is_verbatim("too", ["too expensive"])


CQ = {"kind": "choice_quotes", "source": ["Price was far too high.", "Search was slow."],
      "gold": {"choice": "B", "supporting": ["Price was far too high."]}}


def test_choice_quotes_full_marks():
    s = score_choice_quotes(CQ, {"choice": "B", "quotes": ["Price was far too high."]})
    assert s.value == pytest.approx(0.8)


def test_choice_quotes_wrong_choice_invented_quote():
    s = score_choice_quotes(CQ, {"choice": "A", "quotes": ["Totally invented words here"]})
    assert s.value == 0.0


def test_choice_quotes_off_theme_quote():
    s = score_choice_quotes(CQ, {"choice": "B", "quotes": ["Search was slow."]})
    assert s.value == pytest.approx(0.7) and "off-theme" in s.detail


def test_to_number_variants():
    assert to_number("$1,234.5") == 1234.5
    assert to_number(True) is None
    assert to_number(float("nan")) is None


def test_numeric_tolerance():
    t = {"kind": "numeric", "gold": {"value": 100.0, "rel_tol": 0.01}}
    assert score_numeric(t, {"value": 100.9}).passed
    assert not score_numeric(t, {"value": 102}).passed
    assert score_numeric(t, {"value": "abc"}).value == 0


def test_extract_json_from_fence_and_prose():
    assert extract_json('Sure!\n```json\n{"value": 3}\n```') == {"value": 3}
    assert extract_json('answer: {"a": [1, 2,],}') == {"a": [1, 2]}
    assert extract_json('{"s": "brace } inside"} tail') == {"s": "brace } inside"}


def test_extract_json_none():
    assert extract_json("no json here") is None
    assert extract_json("") is None
