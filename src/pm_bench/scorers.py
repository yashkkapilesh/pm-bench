"""Deterministic scorers. Same answer, same score, every time; no model is involved.

Each scorer takes the task and the parsed answer (a dict, or None when the reply had no JSON)
and returns a ``Score``: a value in [0, 1], a short plain-English detail and the parts it was
built from. A task counts as passed only when it is fully correct (value 1).
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Score:
    value: float
    detail: str
    parts: dict[str, float] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.value >= 0.999


Answer = dict[str, Any] | None


def _strings(x: Any) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, list):
        return [str(v) for v in x if isinstance(v, str | int | float)]
    return []


def _norm_label(s: str) -> str:
    return re.sub(r"[\s_]+", "-", s.strip().lower())


def f1(pred: set[str], gold: set[str]) -> float:
    if not pred and not gold:
        return 1.0
    if not pred or not gold:
        return 0.0
    tp = len(pred & gold)
    if tp == 0:
        return 0.0
    p, r = tp / len(pred), tp / len(gold)
    return 2 * p * r / (p + r)


def score_labels(task: dict[str, Any], ans: Answer) -> Score:
    if ans is None:
        return Score(0.0, "no JSON answer")
    allowed = {_norm_label(x) for x in task.get("labels", [])}
    raw = {_norm_label(x) for x in _strings(ans.get("issues", ans.get("labels")))}
    pred = {x for x in raw if not allowed or x in allowed}
    gold = {_norm_label(x) for x in task["gold"]["labels"]}
    label_f1 = f1(pred, gold)
    unknown = sorted(raw - pred)
    missed, extra = sorted(gold - pred), sorted(pred - gold)
    bits = []
    if missed:
        bits.append("missed " + ", ".join(missed))
    if extra:
        bits.append("extra " + ", ".join(extra))
    if unknown:
        bits.append("unknown " + ", ".join(unknown))
    rubric = task.get("rubric")
    if rubric:
        text = " ".join(_strings(ans.get(rubric.get("field", "top_fix")))).lower()
        hit = 1.0 if any(k.lower() in text for k in rubric.get("keywords", [])) else 0.0
        if not hit:
            bits.append("fix misses the main flaw")
        value = 0.8 * label_f1 + 0.2 * hit
        return Score(value, "; ".join(bits) or "all flaws found",
                     {"f1": label_f1, "rubric": hit})
    return Score(label_f1, "; ".join(bits) or ("correctly clean" if not gold else "exact"),
                 {"f1": label_f1})


def kendall_tau(pred: list[str], gold: list[str]) -> float:
    """Kendall tau-a over the gold items; items missing from ``pred`` go last, in gold order."""
    pos = {x: i for i, x in enumerate(dict.fromkeys(p for p in pred if p in gold))}
    tail = len(pos)
    for x in gold:
        if x not in pos:
            pos[x] = tail
            tail += 1
    n = len(gold)
    if n < 2:
        return 1.0
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            d = pos[gold[i]] - pos[gold[j]]
            if d < 0:
                conc += 1
            elif d > 0:
                disc += 1
    return (conc - disc) / (n * (n - 1) / 2)


def score_ranking(task: dict[str, Any], ans: Answer) -> Score:
    if ans is None:
        return Score(0.0, "no JSON answer")
    gold = [str(x) for x in task["gold"]["ranking"]]
    pred = [p.strip().upper() for p in _strings(ans.get("ranking"))]
    if not pred:
        return Score(0.0, "empty ranking")
    top = 1.0 if pred[0] == gold[0] else 0.0
    tau = kendall_tau(pred, gold)
    value = 0.5 * top + 0.5 * (tau + 1) / 2
    detail = "exact order" if pred[: len(gold)] == gold else (
        f"top pick {pred[0]} ({'right' if top else 'should be ' + gold[0]}), tau {tau:+.2f}")
    return Score(value, detail, {"top1": top, "tau": tau})


def score_subset(task: dict[str, Any], ans: Answer) -> Score:
    if ans is None:
        return Score(0.0, "no JSON answer")
    gold = {str(x) for x in task["gold"]["selected"]}
    pred = {p.strip().upper() for p in _strings(ans.get("selected"))}
    efforts = task.get("efforts") or {}
    cap = task.get("capacity")
    if efforts and cap is not None and sum(efforts.get(p, 0) for p in pred) > cap:
        return Score(0.0, "over capacity", {"jaccard": 0.0})
    if not pred:
        return Score(0.0, "nothing selected")
    jac = len(pred & gold) / len(pred | gold)
    detail = "optimal set" if pred == gold else (
        f"picked {', '.join(sorted(pred))}; best is {', '.join(sorted(gold))}")
    return Score(jac, detail, {"jaccard": jac})


_QUOTE_CHARS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                              "–": "-", "—": "-"})


def norm_quote(s: str) -> str:
    """Fold case, curly quotes, dashes and whitespace; strip wrapping quote marks."""
    s = unicodedata.normalize("NFKC", s).translate(_QUOTE_CHARS)
    s = " ".join(s.split()).strip().strip("\"'").strip()
    return s.lower()


def is_verbatim(quote: str, sources: list[str], min_chars: int = 12) -> bool:
    """True when ``quote`` appears word for word inside one source quote."""
    q = norm_quote(quote).rstrip(".!?,;:").strip()
    if len(q) < min_chars:
        return False
    return any(q in norm_quote(s) for s in sources)


def score_choice_quotes(task: dict[str, Any], ans: Answer) -> Score:
    if ans is None:
        return Score(0.0, "no JSON answer")
    gold = str(task["gold"]["choice"]).upper()
    choice = " ".join(_strings(ans.get("choice"))).strip().upper()[:1]
    right = 1.0 if choice == gold else 0.0
    sources = [str(s) for s in task.get("source", [])]
    support = [str(s) for s in task["gold"].get("supporting", [])]
    quotes = list(dict.fromkeys(_strings(ans.get("quotes"))))[:2]
    verb = sum(1 for q in quotes if is_verbatim(q, sources))
    backs = sum(1 for q in quotes if is_verbatim(q, support))
    value = 0.6 * right + 0.1 * verb + 0.1 * backs
    bits = ["right theme" if right else f"chose {choice or 'nothing'}, gold {gold}",
            f"{verb} of 2 quotes verbatim"]
    if verb and backs < verb:
        off = verb - backs
        bits.append(f"{off} {'quote' if off == 1 else 'quotes'} off-theme")
    return Score(value, "; ".join(bits), {"choice": right, "verbatim": verb / 2,
                                          "supporting": backs / 2})


_NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+")


def to_number(x: Any) -> float | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, int | float):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, str):
        m = _NUM.search(x.replace("$", ""))
        if m:
            try:
                return float(m.group(0).replace(",", ""))
            except ValueError:
                return None
    return None


def score_numeric(task: dict[str, Any], ans: Answer) -> Score:
    if ans is None:
        return Score(0.0, "no JSON answer")
    got = to_number(ans.get("value"))
    gold = float(task["gold"]["value"])
    if got is None:
        return Score(0.0, "no number")
    tol = max(abs(gold) * float(task["gold"].get("rel_tol", 0.01)), 0.01)
    ok = abs(got - gold) <= tol
    return Score(1.0 if ok else 0.0,
                 f"{got:g}" + (" matches" if ok else f", expected {round(gold, 2):g}"),
                 {"error": abs(got - gold)})


SCORERS: dict[str, Callable[[dict[str, Any], Answer], Score]] = {
    "labels": score_labels,
    "ranking": score_ranking,
    "subset": score_subset,
    "choice_quotes": score_choice_quotes,
    "numeric": score_numeric,
}


def score(task: dict[str, Any], ans: Answer) -> Score:
    return SCORERS[task["kind"]](task, ans)
