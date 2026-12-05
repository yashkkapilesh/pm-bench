"""Markdown leaderboard and run summary, for READMEs, PR comments and job summaries."""

from __future__ import annotations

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


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_board_md(runs: list[dict[str, Any]]) -> str:
    title, _ = board_title(runs)
    cats = run_categories(runs)
    out = [f"# {_cell(title)}", "", board_context(runs), ""]
    out.append("| Pos | Entrant | Total | Gap | " + " | ".join(cat_short(c) for c in cats)
               + " | Passed |")
    out.append("|--:|---|--:|--:|" + "--:|" * len(cats) + "--:|")
    lead = runs[0]["summary"]["total"] if runs else 0.0
    for k, r in enumerate(runs, 1):
        s = r["summary"]
        name = _cell(r["entrant"]["name"]) + (" (mock)" if r["entrant"].get("mock") else "")
        secs = " | ".join(score(s["categories"][c]["score"]) if c in s["categories"] else "n/a"
                          for c in cats)
        out.append(f"| {k} | {name} | **{score(s['total'])}** | "
                   f"{gap(round(lead - s['total'], 1))} | {secs} | {s['passed']}/{s['tasks']} |")
    out += ["", "Sectors: " + ", ".join(f"{cat_short(c)} = {cat_name(c)}" for c in cats) + "."]
    if all_mock(runs):
        out += ["", f"> {MOCK_NOTE}"]
    return "\n".join(out) + "\n"


def render_run_md(run: dict[str, Any]) -> str:
    title, _ = run_title(run)
    out = [f"# {_cell(title)}", "", run_context(run), "", "| Sector | Score | Fully correct |",
           "|---|--:|--:|"]
    for c in run_categories([run]):
        cs = run["summary"]["categories"][c]
        out.append(f"| {cat_name(c)} | {score(cs['score'])} | {cs['passed']}/{cs['n']} |")
    out.append(f"| **Total** | **{score(run['summary']['total'])}** | "
               f"{run['summary']['passed']}/{run['summary']['tasks']} |")
    if run["entrant"].get("mock"):
        out += ["", "> Mock baseline, not a model. No real model results are included."]
    return "\n".join(out) + "\n"
