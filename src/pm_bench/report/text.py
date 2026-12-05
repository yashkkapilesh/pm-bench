"""Terminal output: a printed timing sheet. Fits 80 columns, colour only when asked.

The hero number is bold gold, the podium positions take their medal colours, red is kept for
errors. NO_COLOR is honoured by the CLI, which passes ``color=False``.
"""

from __future__ import annotations

import textwrap
from typing import Any

from .common import (
    MOCK_NOTE,
    all_mock,
    board_context,
    board_title,
    cat_name,
    cat_short,
    gap,
    run_categories,
    run_context,
    run_title,
    score,
)
from .html import level

WIDTH = 80
_MEDAL = ("1;33", "1;37", "33")
_LAP = {"l3": "#", "l2": "+", "l1": "-", "l0": "."}


def _wrap(text: str, indent: str = "") -> list[str]:
    return textwrap.wrap(" ".join(text.split()), WIDTH, initial_indent=indent,
                         subsequent_indent=indent, break_on_hyphens=False) or [""]


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def _sgr(on: bool):  # type: ignore[no-untyped-def]
    def f(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if on else text
    return f


def _head(title: str, hero: str, sgr) -> str:  # type: ignore[no-untyped-def]
    if hero and hero in title:
        i = title.rindex(hero)
        return sgr("1", title[:i]) + sgr("1;33", hero) + sgr("1", title[i + len(hero):])
    return sgr("1", title)


def render_board_text(runs: list[dict[str, Any]], color: bool = False) -> str:
    sgr = _sgr(color)
    title, hero = board_title(runs)
    ds = runs[0]["dataset"] if runs else {"sha256": "", "tasks": 0}
    lines = [f"pm-bench leaderboard  dataset {ds['sha256'][:8]}  {ds['tasks']} tasks", "",
             _head(title, hero, sgr), *_wrap(board_context(runs)), ""]
    cats = run_categories(runs)
    head = f"  {'Pos':<5}{'Entrant':<16}{'Total':>6}{'Gap':>8}"
    head += "".join(f"{cat_short(c):>7}" for c in cats) + f"{'Passed':>8}"
    lines.append(sgr("2", head) if color else head)
    lead = runs[0]["summary"]["total"] if runs else 0.0
    for k, r in enumerate(runs):
        s = r["summary"]
        pos = f"P{k + 1}"
        pos_c = sgr(_MEDAL[k], f"{pos:<5}") if k < 3 else f"{pos:<5}"
        row = (f"  {pos_c}{_cut(r['entrant']['name'], 15):<16}{score(s['total']):>6}"
               f"{gap(round(lead - s['total'], 1)):>8}")
        row += "".join(f"{score(s['categories'][c]['score']) if c in s['categories'] else 'n/a':>7}"
                       for c in cats)
        row += f"{str(s['passed']) + '/' + str(s['tasks']):>8}"
        lines.append(row)
    lines.append("")
    if all_mock(runs):
        lines.extend(_wrap(MOCK_NOTE))
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_run_text(run: dict[str, Any], color: bool = False, details: bool = False) -> str:
    sgr = _sgr(color)
    title, hero = run_title(run)
    ent = run["entrant"]
    lines = [f"pm-bench run  {ent.get('label') or ent['name']}", "", _head(title, hero, sgr),
             *_wrap(run_context(run)), ""]
    head = f"  {'Sector':<26}{'Score':>6}{'Passed':>8}  Laps"
    lines.append(sgr("2", head) if color else head)
    for c in run_categories([run]):
        cs = run["summary"]["categories"][c]
        laps = "".join(_LAP[level(i["score"])] for i in run["items"] if i["category"] == c)
        lines.append(f"  {cat_name(c):<26}{score(cs['score']):>6}"
                     f"{str(cs['passed']) + '/' + str(cs['n']):>8}  {laps}")
    lines.append("  Laps: # fully correct, + half or more, - some credit, . nothing")
    s = run["summary"]
    if s["unparsed"]:
        lines += ["", sgr("33", f"{s['unparsed']} replies had no valid JSON answer.")]
    if s["errors"]:
        lines.append(sgr("31", f"{s['errors']} requests failed; see the run file."))
    if details:
        lines += ["", sgr("1", "Tasks that lost points"), ""]
        for i in run["items"]:
            if i["score"] < 0.999:
                lines.append(f"  {i['id']:<11}{round(100 * i['score']):>4}  "
                             f"{_cut(i['detail'], WIDTH - 19)}")
    if ent.get("mock"):
        lines += ["", *_wrap("Mock baseline, not a model. No real model results are included.")]
    return "\n".join(line.rstrip() for line in lines) + "\n"
