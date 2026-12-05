"""Shared design tokens, fonts, text fitting and wording for every renderer.

Signature object: a race timing sheet. Positions, totals and sector times (here: category
scores) printed on a white sheet pinned to a slate ink field with a chequered band. The only
colours are the three medals and the fastest-sector violet, as on a real timing screen.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from importlib import resources
from typing import Any

from ..dataset import BY_ID, CATEGORY_IDS

TOOL = "pm-bench"
REPO = "github.com/yashkkapilesh/pm-bench"

INK_FIELD = "#0F172A"   # slate ink: the field
FIELD_INK_2 = "#B6C0CF"  # secondary text on the field (AA on #0F172A)
FIELD_RULE = "#334155"
SHEET = "#FFFFFF"
SHEET_RULE = "#E2E8F0"
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"
BAR = "#0F172A"
BAR_TRACK = "#EEF1F5"
GOLD = "#D4A72C"
SILVER = "#A3ADB9"
BRONZE = "#B4733F"
MEDALS = (GOLD, SILVER, BRONZE)
MEDAL_NAMES = ("Gold", "Silver", "Bronze")
BEST = "#6D28D9"  # fastest sector, as on a timing screen

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6

MOCK_DETAIL = ("These entrants are rule scripts and random guessers that ship with pm-bench, "
               "so the harness and reports can be checked without a key.")
MOCK_NOTE = "Mock baselines only. No real model results are included. " + MOCK_DETAIL


def e(text: object) -> str:
    return escape(str(text), quote=True)


# --------------------------------------------------------------------------- numbers / words


def score(v: float) -> str:
    return f"{v:.1f}"


def gap(v: float) -> str:
    return "Leader" if v == 0 else f"-{v:.1f}"


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def cat_name(cid: str) -> str:
    return BY_ID[cid].name if cid in BY_ID else cid


def cat_short(cid: str) -> str:
    return BY_ID[cid].short if cid in BY_ID else cid


def run_categories(runs: list[dict[str, Any]]) -> list[str]:
    seen = {c for r in runs for c in r["summary"]["categories"]}
    return [c for c in CATEGORY_IDS if c in seen]


def best_by_category(runs: list[dict[str, Any]]) -> dict[str, float]:
    out: dict[str, float] = {}
    for c in run_categories(runs):
        vals = [r["summary"]["categories"][c]["score"] for r in runs
                if c in r["summary"]["categories"]]
        if vals:
            out[c] = max(vals)
    return out


def all_mock(runs: list[dict[str, Any]]) -> bool:
    return bool(runs) and all(r["entrant"].get("mock") for r in runs)


def any_mock(runs: list[dict[str, Any]]) -> bool:
    return any(r["entrant"].get("mock") for r in runs)


def board_title(runs: list[dict[str, Any]]) -> tuple[str, str]:
    """(finding, hero figure) for a leaderboard."""
    if not runs:
        return "No runs yet", ""
    lead = runs[0]
    total = score(lead["summary"]["total"])
    return f"{lead['entrant']['name']} leads at {total} of 100", total


def board_context(runs: list[dict[str, Any]]) -> str:
    if not runs:
        return "Run pm-bench with a provider to add an entrant."
    n = len(runs)
    tasks = runs[0]["summary"]["tasks"]
    parts = [f"{plural(n, 'entrant', 'entrants')} on {tasks} product-management tasks."]
    if n > 1:
        g = runs[0]["summary"]["total"] - runs[1]["summary"]["total"]
        parts.append(f"{score(g)} points clear of {runs[1]['entrant']['name']}.")
    if all_mock(runs):
        parts.append("Every entrant here is a mock baseline, not a model.")
    elif any_mock(runs):
        parts.append("Entrants marked mock are baselines, not models.")
    return " ".join(parts)


def run_title(run: dict[str, Any]) -> tuple[str, str]:
    total = score(run["summary"]["total"])
    return f"{run['entrant']['name']} scored {total} of 100", total


def run_context(run: dict[str, Any]) -> str:
    from ..harness import strengths

    s = run["summary"]
    cats = s["categories"]
    bits = [f"Fully correct on {s['passed']} of {plural(s['tasks'], 'task', 'tasks')}."]
    sw = strengths(run)
    if sw:
        best, worst = sw
        bits.append(f"Strongest on {cat_name(best).lower()} ({score(cats[best]['score'])}), "
                    f"weakest on {cat_name(worst).lower()} ({score(cats[worst]['score'])}).")
    if run["entrant"].get("mock"):
        bits.append("This is a mock baseline, not a model.")
    return " ".join(bits)


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px; else the
    smallest size with the last line ellipsized."""
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


def fit_size(text: str, width: float, start: int, minimum: int, weight: int = 900,
             mono: bool = False) -> int:
    """Largest font size from ``start`` down to ``minimum`` at which one line fits."""
    size = start
    while size > minimum and text_width(text, size, weight, mono) > width:
        size -= 2
    return size


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("pm_bench").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css


def chequer_svg(width: int, square: int = 12, rows: int = 2, light: str = "#FFFFFF",
                dark: str = INK_FIELD, y: int = 0, pattern_id: str = "chq") -> str:
    """A chequered flag strip as an SVG fragment (a <pattern> plus one rect)."""
    s = square
    return (f'<defs><pattern id="{pattern_id}" width="{2 * s}" height="{2 * s}" '
            f'patternUnits="userSpaceOnUse" y="{y}"><rect width="{2 * s}" height="{2 * s}" '
            f'fill="{dark}"/><rect width="{s}" height="{s}" fill="{light}"/>'
            f'<rect x="{s}" y="{s}" width="{s}" height="{s}" fill="{light}"/></pattern></defs>'
            f'<rect x="0" y="{y}" width="{width}" height="{rows * s}" '
            f'fill="url(#{pattern_id})"/>')
