"""SVG share cards (1200x630): the finding and hero number on the slate field, the timing sheet
(leaderboard) or lap chart (single run) on a white sheet at the right. Self-contained: the sans
font and mono font are embedded, there are no external images, and every string is escaped
and fitted with an ellipsis."""

from __future__ import annotations

from typing import Any

from ..harness import strengths
from .common import (
    BEST,
    FIELD_INK_2,
    INK_FIELD,
    MEDALS,
    MONO,
    REPO,
    SANS,
    TOOL,
    all_mock,
    any_mock,
    best_by_category,
    cat_name,
    cat_short,
    chars_for,
    chequer_svg,
    e,
    fit_headline,
    fit_size,
    font_face_css,
    run_categories,
    score,
    truncate,
)
from .html import level

W, H, M = 1200, 630, 64
SX, SY, SW = 616, 72, 520  # the sheet
PAD = 28
LX, LW = M, SX - M - 56  # left column
HERO = "#F2C94C"
SHEET_INK = "#0F172A"
SHEET_INK_2 = "#475569"
SHEET_RULE = "#E2E8F0"
TRACK = "#EEF1F5"
LEVEL_FILL = {"l3": "#0F172A", "l2": "#64748B", "l1": "#CBD5E1", "l0": "#FFFFFF"}


def _open(title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}" role="img" aria-label="{e(title)}">'
            f"<title>{e(title)}</title><style>{font_face_css(mono=True)}"
            f"text{{font-family:{SANS}}}.m{{font-family:{MONO}}}</style>"
            f'<rect width="{W}" height="{H}" fill="{INK_FIELD}"/>'
            + chequer_svg(W, 12, 2, "#FFFFFF", INK_FIELD))


def _left(meta: str, headline: str, hero: str, hero_label: str) -> str:
    out = [f'<text x="{LX}" y="104" font-size="22" font-weight="600" fill="{FIELD_INK_2}">'
           f"{e(truncate(meta, chars_for(LW, 22, 600)))}</text>"]
    size, lines = fit_headline(headline, LW, (56, 52, 48, 44, 40), 2)
    y = 104 + 24 + size
    for i, line in enumerate(lines):
        out.append(f'<text x="{LX}" y="{y + i * (size + 6)}" font-size="{size}" '
                   f'font-weight="800" fill="#FFFFFF" letter-spacing="-1">{e(line)}</text>')
    hs = fit_size(hero, LW - 150, 160, 96, 900)
    hy = 446
    out.append(f'<text x="{LX - 6}" y="{hy}" font-size="{hs}" font-weight="900" fill="{HERO}" '
               f'letter-spacing="-4">{e(hero)}<tspan dx="16" font-size="40" font-weight="700" '
               f'letter-spacing="0" fill="{FIELD_INK_2}">/100</tspan></text>')
    out.append(f'<text x="{LX}" y="{hy + 44}" font-size="22" fill="{FIELD_INK_2}">'
               f"{e(truncate(hero_label, chars_for(LW, 22, 400)))}</text>")
    return "".join(out)


def _footer() -> str:
    return (f'<text x="{M}" y="{H - 40}" font-size="20" fill="{FIELD_INK_2}">'
            f'<tspan font-weight="700" fill="#FFFFFF">{TOOL}</tspan>'
            f'<tspan dx="16">Part of the PM tools family</tspan>'
            f'<tspan dx="16">{REPO}</tspan></text>')


def _sheet_frame(height: int, head: str, right: str, foot: str) -> str:
    x0 = SX + PAD
    x1 = SX + SW - PAD
    return (f'<rect x="{SX}" y="{SY}" width="{SW}" height="{height}" fill="#FFFFFF"/>'
            f'<text x="{x0}" y="{SY + 44}" font-size="22" font-weight="800" '
            f'fill="{SHEET_INK}">{e(head)}</text>'
            f'<text x="{x1}" y="{SY + 44}" font-size="16" fill="{SHEET_INK_2}" '
            f'text-anchor="end">{e(right)}</text>'
            f'<line x1="{x0}" x2="{x1}" y1="{SY + 60}" y2="{SY + 60}" stroke="{SHEET_INK}"/>'
            f'<line x1="{x0}" x2="{x1}" y1="{SY + 64}" y2="{SY + 64}" stroke="{SHEET_INK}"/>'
            f'<text x="{x0}" y="{SY + height - 20}" font-size="16" fill="{SHEET_INK_2}">'
            f"{e(truncate(foot, chars_for(SW - 2 * PAD, 16, 400)))}</text>")


def render_board_svg(runs: list[dict[str, Any]]) -> str:
    """Leaderboard card. ``runs`` in finishing order."""
    lead = runs[0] if runs else None
    name = lead["entrant"]["name"] if lead else "Nobody"
    total = score(lead["summary"]["total"]) if lead else "0.0"
    title = f"{name} leads the pm-bench field at {total} of 100"
    tasks = lead["summary"]["tasks"] if lead else 0
    meta = f"pm-bench leaderboard · {tasks} PM tasks"
    out = [_open(title), _left(meta, f"{name} leads the field", total,
                               "total score, the mean of five sectors")]
    cats = run_categories(runs)
    best = best_by_category(runs)
    shown = runs[:5]
    row_h = 74
    top = SY + 100
    height = (top - SY) + row_h * len(shown) + 52
    foot = ("Mock baselines only. No real model results." if all_mock(runs) else
            "Includes mock baselines (rule scripts, not models)." if any_mock(runs) else
            "Results supplied by the run files' authors.")
    out.append(_sheet_frame(height, "Classification", f"{len(runs)} entrants", foot))
    x0, x1 = SX + PAD, SX + SW - PAD
    name_x = x0 + 48
    bars_x, bars_w = name_x, x1 - 110 - name_x
    seg = bars_w / max(1, len(cats))
    for j, c in enumerate(cats):  # sector heads
        out.append(f'<text x="{bars_x + j * seg:.0f}" y="{top - 12}" font-size="16" '
                   f'fill="{SHEET_INK_2}">{e(cat_short(c))}</text>')
    out.append(f'<text x="{x1}" y="{top - 12}" font-size="16" fill="{SHEET_INK_2}" '
               f'text-anchor="end">Total</text>')
    for k, r in enumerate(shown):
        y = top + k * row_h
        cy = y + 26
        if k < 3:
            out.append(f'<circle cx="{x0 + 16}" cy="{cy}" r="17" fill="{MEDALS[k]}"/>')
            fill = "#FFFFFF" if k == 2 else "#111111"
        else:
            out.append(f'<circle cx="{x0 + 16}" cy="{cy}" r="16.5" fill="none" '
                       f'stroke="{SHEET_RULE}"/>')
            fill = SHEET_INK
        out.append(f'<text class="m" x="{x0 + 16}" y="{cy + 6}" font-size="17" '
                   f'font-weight="700" fill="{fill}" text-anchor="middle">{k + 1}</text>')
        nm = truncate(r["entrant"]["name"], chars_for(bars_w, 24, 700))
        out.append(f'<text x="{name_x}" y="{y + 26}" font-size="24" font-weight="700" '
                   f'fill="{SHEET_INK}">{e(nm)}</text>')
        out.append(f'<text class="m" x="{x1}" y="{y + 34}" font-size="30" font-weight="700" '
                   f'fill="{SHEET_INK}" text-anchor="end" letter-spacing="-1">'
                   f'{score(r["summary"]["total"])}</text>')
        for j, c in enumerate(cats):
            v = r["summary"]["categories"].get(c, {}).get("score", 0.0)
            bx = bars_x + j * seg
            bw = seg - 10
            colour = BEST if len(runs) > 1 and v == best.get(c) and v > 0 else SHEET_INK
            out.append(f'<rect x="{bx:.1f}" y="{y + 44}" width="{bw:.1f}" height="8" '
                       f'fill="{TRACK}"/><rect x="{bx:.1f}" y="{y + 44}" '
                       f'width="{bw * v / 100:.1f}" height="8" fill="{colour}"/>')
        if k < len(shown) - 1:
            out.append(f'<line x1="{x0}" x2="{x1}" y1="{y + row_h - 8}" y2="{y + row_h - 8}" '
                       f'stroke="{SHEET_RULE}"/>')
    out.append(_footer())
    out.append("</svg>")
    return "".join(out) + "\n"


def render_run_svg(run: dict[str, Any]) -> str:
    """Single-run card: headline from strengths, hero total, lap chart on the sheet."""
    name = run["entrant"]["name"]
    total = score(run["summary"]["total"])
    sw = strengths(run)
    headline = f"Strongest on {cat_name(sw[0]).lower()}" if sw else f"{name} on pm-bench"
    title = f"{name} scored {total} of 100 on pm-bench"
    mock = run["entrant"].get("mock")
    meta = f"pm-bench · {name}" + (" (mock baseline)" if mock else "")
    s = run["summary"]
    out = [_open(title), _left(meta, headline, total,
                               f"{s['passed']} of {s['tasks']} tasks fully correct")]
    cats = run_categories([run])
    row_h = 70
    top = SY + 80
    height = (top - SY) + row_h * len(cats) + 40
    foot = "Mock baseline, not a model. No real model results." if mock else \
        "One square per task. Dark: fully correct."
    out.append(_sheet_frame(height, "Lap chart", "one square per task", foot))
    x0, x1 = SX + PAD, SX + SW - PAD
    for k, c in enumerate(cats):
        y = top + k * row_h
        cs = s["categories"][c]
        out.append(f'<text x="{x0}" y="{y + 20}" font-size="20" font-weight="700" '
                   f'fill="{SHEET_INK}">{e(truncate(cat_name(c), 26))}</text>')
        out.append(f'<text class="m" x="{x1}" y="{y + 22}" font-size="24" font-weight="700" '
                   f'fill="{SHEET_INK}" text-anchor="end">{score(cs["score"])}</text>')
        items = [i for i in run["items"] if i["category"] == c][:20]
        size, gapx = 18.0, (x1 - x0 - 20 * 18.0) / 19
        for j, it in enumerate(items):
            lv = level(it["score"])
            stroke = ' stroke="#CBD5E1"' if lv == "l0" else ""
            out.append(f'<rect x="{x0 + j * (size + gapx):.1f}" y="{y + 30}" width="{size}" '
                       f'height="{size}" fill="{LEVEL_FILL[lv]}"{stroke}/>')
    out.append(_footer())
    out.append("</svg>")
    return "".join(out) + "\n"
