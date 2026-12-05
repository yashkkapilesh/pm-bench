"""Self-contained HTML: the leaderboard and the per-run report (no JavaScript, strict CSP).

Both open on a slate ink field under a chequered band. The leaderboard's picture is a timing
sheet (positions, totals, gaps, one sector per category, medals for the top three, violet for
the best score in each sector). The run report's picture is a lap chart: every task is one
square, grouped by category. Details follow on white.
"""

from __future__ import annotations

from typing import Any

from .. import __version__
from ..dataset import BY_ID
from ..harness import strengths
from .common import (
    BEST,
    BRONZE,
    FIELD_INK_2,
    GOLD,
    INK_FIELD,
    MEDAL_NAMES,
    MOCK_DETAIL,
    MOCK_NOTE,
    MONO,
    REPO,
    SANS,
    SILVER,
    TOOL,
    all_mock,
    any_mock,
    best_by_category,
    board_context,
    board_title,
    cat_name,
    cat_short,
    e,
    font_face_css,
    gap,
    plural,
    run_categories,
    run_context,
    run_title,
    score,
)
from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "field": INK_FIELD, "field-ink": "#FFFFFF", "field-ink-2": FIELD_INK_2,
    "field-rule": "#334155", "sheet": "#FFFFFF", "sheet-ink": "#0F172A",
    "sheet-ink-2": "#475569", "sheet-rule": "#E2E8F0", "sheet-rule-2": "#0F172A",
    "bar": "#0F172A", "track": "#EEF1F5", "best": BEST, "gold": GOLD, "silver": SILVER,
    "bronze": BRONZE, "hero": "#F2C94C", "panel": "#F8FAFC", "focus": "#111111",
    "l3": "#0F172A", "l2": "#64748B", "l1": "#CBD5E1", "l0": "#FFFFFF", "l0-edge": "#CBD5E1",
    "chq-a": "#FFFFFF", "chq-b": "#0F172A",
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "field": "#0B1120", "field-ink": "#F2F2F2", "field-ink-2": "#AEB9C9",
    "field-rule": "#26324A", "sheet": "#161D2C", "sheet-ink": "#F1F5F9",
    "sheet-ink-2": "#A7B3C4", "sheet-rule": "#26324A", "sheet-rule-2": "#94A3B8",
    "bar": "#E2E8F0", "track": "#232C3D", "best": "#B794F6", "gold": GOLD, "silver": SILVER,
    "bronze": BRONZE, "hero": "#F2C94C", "panel": "#1A1A1A", "focus": "#F2F2F2",
    "l3": "#E2E8F0", "l2": "#7C8BA1", "l1": "#3A4559", "l0": "#161D2C", "l0-edge": "#3A4559",
    "chq-a": "#E2E8F0", "chq-b": "#0B1120",
}


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}p{{margin:0}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em;font-weight:700}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}}

/* The field: chequered band, finding, figures, and the sheet. */
.chq{{height:24px;background:repeating-conic-gradient(var(--chq-a) 0 25%,var(--chq-b) 0 50%)
0 0/24px 24px}}
.band{{background:var(--field);color:var(--field-ink);padding:48px 0 64px}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 16px;
max-width:20ch;text-wrap:balance}}
h1 .hero{{color:var(--hero);white-space:nowrap}}
.context{{max-width:62ch;color:var(--field-ink)}}
.figs{{display:flex;flex-wrap:wrap;margin:32px 0 40px;padding:0}}
.figs div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;
padding:0 32px 0 0;margin:0 32px 16px 0;border-right:1px solid var(--field-rule);min-width:0}}
.figs div:last-child{{border-right:0;margin-right:0;padding-right:0}}
.figs dd{{margin:0;font-size:44px;line-height:1;font-weight:800;letter-spacing:-.02em}}
.figs dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}
.note{{margin-top:16px;font-size:13px;color:var(--field-ink-2);max-width:80ch}}
.note b{{color:var(--field-ink);font-weight:600}}

/* The timing sheet. */
figure{{margin:0}}
.sheet{{background:var(--sheet);color:var(--sheet-ink);padding:24px 28px 20px;
box-shadow:0 0 0 1px rgba(0,0,0,.04)}}
.sheet-head{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 24px;
align-items:baseline;padding-bottom:12px;border-bottom:3px double var(--sheet-rule-2)}}
.sheet-head b{{font-size:16px;font-weight:800;letter-spacing:-.01em}}
.sheet-head span{{font-size:13px;color:var(--sheet-ink-2)}}
.sheet table{{border-collapse:collapse;width:100%;font-size:13px}}
.sheet th{{font-weight:600;color:var(--sheet-ink-2);text-align:left;padding:12px 12px 8px 0;
border-bottom:1px solid var(--sheet-rule-2);white-space:nowrap}}
.sheet th.num{{text-align:right}}
.sheet td{{padding:14px 12px 14px 0;border-bottom:1px solid var(--sheet-rule);vertical-align:middle}}
.sheet tr:last-child td{{border-bottom:0}}
.pos{{width:52px}}
.medal{{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:50%;
font:700 14px/1 {MONO};color:#111}}
.medal.p1{{background:var(--gold)}}.medal.p2{{background:var(--silver)}}
.medal.p3{{background:var(--bronze);color:#fff}}
.medal.px{{background:transparent;color:var(--sheet-ink);box-shadow:inset 0 0 0 1px var(--sheet-rule)}}
.who{{min-width:180px}}
.who b{{display:block;font-size:16px;font-weight:700;line-height:1.3}}
.who small{{display:block;font-size:13px;color:var(--sheet-ink-2);font-family:{MONO};
overflow-wrap:anywhere}}
.total{{font:700 24px/1 {MONO};letter-spacing:-.02em;text-align:right;white-space:nowrap}}
.gapc{{font:400 13px/1 {MONO};color:var(--sheet-ink-2);text-align:right;white-space:nowrap}}
.sec{{width:96px;text-align:right}}
.sec span{{font:500 15px/1 {MONO};font-variant-numeric:tabular-nums}}
.sec i{{display:block;height:4px;margin-top:8px;background:var(--track);position:relative}}
.sec i b{{position:absolute;left:0;top:0;bottom:0;background:var(--bar)}}
.sec.best span{{color:var(--best);font-weight:700}}.sec.best i b{{background:var(--best)}}
.passc{{font:400 13px/1 {MONO};text-align:right;white-space:nowrap;color:var(--sheet-ink-2)}}
.sheet-foot{{display:flex;flex-wrap:wrap;gap:8px 24px;margin-top:12px;padding-top:12px;
border-top:1px solid var(--sheet-rule);font-size:13px;color:var(--sheet-ink-2)}}
.key{{display:inline-flex;align-items:center;gap:8px}}
.key i{{display:inline-block;width:14px;height:14px;border-radius:50%}}
.key i.sq{{border-radius:0}}
.sheet-m{{display:none;list-style:none;margin:0;padding:0}}

/* The lap chart (run report). */
.laps{{display:grid;gap:0;margin-top:4px}}
.lap{{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr) 72px;gap:0 20px;
align-items:center;padding:14px 0;border-bottom:1px solid var(--sheet-rule)}}
.lap:last-child{{border-bottom:0}}
.lap .lab b{{display:block;font-size:16px;font-weight:700;line-height:1.3}}
.lap .lab small{{display:block;font-size:13px;color:var(--sheet-ink-2)}}
.cells{{display:grid;grid-template-columns:repeat(20,minmax(0,1fr));gap:4px}}
.cells i{{display:block;aspect-ratio:1;max-height:36px;background:var(--l0);
box-shadow:inset 0 0 0 1px var(--l0-edge)}}
.cells i.l3{{background:var(--l3);box-shadow:none}}
.cells i.l2{{background:var(--l2);box-shadow:none}}
.cells i.l1{{background:var(--l1);box-shadow:none}}
.lap .total{{font-size:24px}}

/* Details on white. */
main section{{padding:72px 0 0}}
.lead-in{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.cats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));
gap:8px 48px;margin-top:24px}}
.cat{{padding:16px 0 20px;border-top:1px solid var(--rule);min-width:0}}
.cat p{{margin-top:4px;color:var(--ink-2);font-size:13px;max-width:60ch}}
.bars{{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:8px}}
.bars li{{display:grid;grid-template-columns:minmax(0,140px) minmax(0,1fr) 48px;gap:12px;
align-items:center;font-size:13px}}
.bars .n{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.bars .t{{height:8px;background:var(--track);position:relative}}
.bars .t b{{position:absolute;left:0;top:0;bottom:0;background:var(--bar)}}
.bars li.best .t b{{background:var(--best)}}
.bars li.best .v{{color:var(--best);font-weight:700}}
.bars .v{{font-family:{MONO};text-align:right;font-variant-numeric:tabular-nums}}
.scroll{{overflow-x:auto;margin-top:24px}}
table.tasks{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
.tasks th,.tasks td{{text-align:left;padding:10px 16px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
.tasks th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
.tasks th.num,.tasks td.num{{text-align:right}}
.tasks td.t{{font-size:16px;min-width:200px}}
.tasks td.d{{color:var(--ink-2);min-width:220px}}
.tasks tr.grp td{{padding-top:32px;font-size:16px;font-weight:700;border-bottom-color:var(--ink)}}
.tasks tr.grp td span{{font-weight:400;color:var(--ink-2);font-size:13px;margin-left:12px}}
.mark{{display:inline-block;width:12px;height:12px;vertical-align:-1px;margin-right:8px;
background:var(--l0);box-shadow:inset 0 0 0 1px var(--l0-edge)}}
.mark.l3{{background:var(--l3);box-shadow:none}}.mark.l2{{background:var(--l2);box-shadow:none}}
.mark.l1{{background:var(--l1);box-shadow:none}}
.method{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.method dt,.method dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0}}
.method dt{{font-weight:600}}
.method dd{{color:var(--ink-2);max-width:70ch;overflow-wrap:anywhere}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre;font-size:13px;line-height:1.6}}
footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (max-width:760px){{
h1{{font-size:40px}}
.band{{padding:32px 0 48px}}
.figs dd{{font-size:36px}}
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:0 24px;margin:24px 0 32px}}
.figs div{{padding:12px 0 16px;margin:0;border-right:0;border-top:1px solid var(--field-rule)}}
.sheet{{padding:16px 16px 12px}}
.sheet table{{display:none}}
.sheet-m{{display:block}}
.sheet-m li{{display:grid;grid-template-columns:40px minmax(0,1fr) auto;gap:4px 12px;
align-items:center;padding:14px 0;border-bottom:1px solid var(--sheet-rule)}}
.sheet-m li:last-child{{border-bottom:0}}
.sheet-m .who{{min-width:0}}
.sheet-m .splits{{grid-column:2 / -1;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));
gap:8px;margin-top:4px}}
.sheet-m .splits div{{font-size:13px;line-height:1.3;color:var(--sheet-ink-2);min-width:0}}
.sheet-m .splits div b{{display:block;font:600 13px/1.4 {MONO};color:var(--sheet-ink)}}
.sheet-m .splits div.best b{{color:var(--best)}}
.lap{{grid-template-columns:minmax(0,1fr) auto;gap:8px 12px}}
.lap .cells{{grid-column:1 / -1;grid-row:2;gap:3px}}
.method{{grid-template-columns:minmax(0,1fr)}}
.method dd{{border-top:0;padding-top:0}}
}}
@media (max-width:440px){{h1{{font-size:34px}}.figs dd{{font-size:30px}}}}
@media print{{.chq{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
"""


def _page(title: str, body: str) -> str:
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
            f'<meta name="generator" content="{TOOL} {__version__}">\n'
            f'<title>{e(title)}</title>\n<style>{_css()}</style>\n</head>\n<body>\n'
            f'<a class="skip" href="#main">Skip to details</a>\n{body}\n</body>\n</html>\n')


def _headline(title: str, hero: str) -> str:
    if hero and hero in title:
        i = title.rindex(hero)
        return (f"{e(title[:i])}<span class=\"hero\">{e(hero)}</span>"
                f"{e(title[i + len(hero):])}")
    return e(title)


def _figs(figs: list[tuple[str, str]]) -> str:
    return '<dl class="figs">' + "".join(
        f"<div><dt>{e(lab)}</dt><dd>{e(val)}</dd></div>" for val, lab in figs) + "</dl>"


def _medal(pos: int) -> str:
    cls = f"p{pos}" if pos <= 3 else "px"
    label = f"{MEDAL_NAMES[pos - 1]}, position {pos}" if pos <= 3 else f"Position {pos}"
    return f'<span class="medal {cls}" role="img" aria-label="{label}">{pos}</span>'


def _footer(note: str) -> str:
    return (f'<footer><div class="wrap"><div class="lockup"><b>{TOOL}</b>'
            f'<span>Part of the PM tools family</span><a href="https://{REPO}">{REPO}</a></div>'
            f'<p class="small">{e(note)}</p></div></footer>')


def _entrant_sub(run: dict[str, Any]) -> str:
    ent = run["entrant"]
    sub = ent.get("label") or ""
    if ent.get("mock"):
        sub = f"{sub} · mock baseline" if sub else "mock baseline"
    return sub


# --------------------------------------------------------------------------- leaderboard


def _sheet(runs: list[dict[str, Any]], cats: list[str], ds_line: str) -> str:
    best = best_by_category(runs)
    lead = runs[0]["summary"]["total"] if runs else 0.0
    head = ('<tr><th class="pos" scope="col">Pos</th><th scope="col">Entrant</th>'
            '<th class="num" scope="col">Total</th><th class="num" scope="col">Gap</th>'
            + "".join(f'<th class="num sec" scope="col" title="{e(cat_name(c))}">'
                      f'{e(cat_short(c))}</th>' for c in cats)
            + '<th class="num" scope="col">Passed</th></tr>')
    rows, mrows = [], []
    for pos, r in enumerate(runs, 1):
        s = r["summary"]
        cells, splits = [], []
        for c in cats:
            v = s["categories"].get(c, {}).get("score")
            if v is None:
                cells.append('<td class="sec"><span>n/a</span></td>')
                splits.append(f"<div>{e(cat_short(c))}<b>n/a</b></div>")
                continue
            is_best = len(runs) > 1 and v == best.get(c) and v > 0
            cls = "sec best" if is_best else "sec"
            title = f"{cat_name(c)}: {score(v)}" + (" (best in sector)" if is_best else "")
            cells.append(f'<td class="{cls}" title="{e(title)}"><span>{score(v)}</span>'
                         f'<i><b style="width:{v:.1f}%"></b></i></td>')
            splits.append(f'<div class="{"best" if is_best else ""}">{e(cat_short(c))}'
                          f"<b>{score(v)}</b></div>")
        name = e(r["entrant"]["name"])
        sub = e(_entrant_sub(r))
        rows.append(
            f'<tr><td class="pos">{_medal(pos)}</td><td class="who"><b>{name}</b>'
            f'<small>{sub}</small></td><td class="total">{score(s["total"])}</td>'
            f'<td class="gapc">{gap(round(lead - s["total"], 1))}</td>{"".join(cells)}'
            f'<td class="passc">{s["passed"]}/{s["tasks"]}</td></tr>')
        msub = e("mock baseline" if r["entrant"].get("mock") else r["entrant"].get("label", ""))
        mrows.append(
            f'<li><span>{_medal(pos)}</span><span class="who"><b>{name}</b><small>{msub}</small>'
            f'</span><span class="total">{score(s["total"])}</span>'
            f'<div class="splits">{"".join(splits)}</div></li>')
    return (f'<figure class="sheet" aria-label="Timing sheet"><div class="sheet-head">'
            f'<b>Classification</b><span>{e(ds_line)}</span></div>'
            f'<div style="overflow-x:auto"><table><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            f'<ol class="sheet-m" aria-hidden="true">{"".join(mrows)}</ol>'
            f'<figcaption class="sheet-foot"><span class="key"><i style="background:{GOLD}">'
            f'</i>Gold</span><span class="key"><i style="background:{SILVER}"></i>Silver</span>'
            f'<span class="key"><i style="background:{BRONZE}"></i>Bronze</span>'
            f'<span class="key"><i class="sq" style="background:var(--best)"></i>Best score in '
            f'the sector</span><span>Scores out of 100; total is the mean of the five '
            f'sectors.</span></figcaption></figure>')


def _sector_blocks(runs: list[dict[str, Any]], cats: list[str]) -> str:
    best = best_by_category(runs)
    out = []
    for c in cats:
        cat = BY_ID[c]
        ranked = sorted(runs, key=lambda r: -r["summary"]["categories"].get(c, {}).get("score", 0))
        bars = []
        for r in ranked:
            v = r["summary"]["categories"].get(c, {}).get("score", 0.0)
            cls = ' class="best"' if len(runs) > 1 and v == best.get(c) and v > 0 else ""
            bars.append(f'<li{cls}><span class="n">{e(r["entrant"]["name"])}</span>'
                        f'<span class="t"><b style="width:{v:.1f}%"></b></span>'
                        f'<span class="v">{score(v)}</span></li>')
        n = runs[0]["summary"]["categories"].get(c, {}).get("n", 0)
        out.append(f'<div class="cat"><h3>{e(cat.name)} <span class="small">'
                   f'{plural(n, "task", "tasks")}</span></h3><p>{e(cat.what)}</p>'
                   f'<p>{e(cat.scorer)}</p><ul class="bars">{"".join(bars)}</ul></div>')
    return "".join(out)


def _dataset_line(runs: list[dict[str, Any]]) -> str:
    if not runs:
        return ""
    ds = runs[0]["dataset"]
    return f"Dataset {ds['sha256'][:8]} · {ds['tasks']} tasks"


@enhance_report
def render_leaderboard(runs: list[dict[str, Any]]) -> str:
    """``runs`` must already be in finishing order (see ``harness.standings``)."""
    title, hero = board_title(runs)
    cats = run_categories(runs)
    ds_line = _dataset_line(runs)
    figs: list[tuple[str, str]] = []
    if runs:
        figs.append((score(runs[0]["summary"]["total"]), f"{runs[0]['entrant']['name']}, total"))
        if len(runs) > 1:
            figs.append((score(runs[0]["summary"]["total"] - runs[1]["summary"]["total"]),
                         "points ahead of second"))
        figs.append((str(runs[0]["summary"]["tasks"]), "tasks in 5 categories"))
        figs.append((str(len(runs)), "entrants"))
    hashes = {r["dataset"]["sha256"] for r in runs}
    warn = ("" if len(hashes) <= 1 else
            '<p class="note"><b>Warning:</b> these runs used different datasets, so totals '
            "are not comparable.</p>")
    mock = ""
    if all_mock(runs):
        mock = f'<p class="note"><b>No real model results.</b> {e(MOCK_DETAIL)}</p>'
    elif any_mock(runs):
        mock = ('<p class="note"><b>Mixed field.</b> Entrants marked mock baseline are rule '
                "scripts that ship with pm-bench, not models.</p>")
    band = (f'<div class="chq" aria-hidden="true"></div><header class="band"><div class="wrap">'
            f'<p class="meta">{TOOL} leaderboard · {e(ds_line)}</p>'
            f"<h1>{_headline(title, hero)}</h1><p class=\"context\">{e(board_context(runs))}</p>"
            f"{_figs(figs)}{_sheet(runs, cats, ds_line) if runs else ''}{mock}{warn}"
            f"</div></header>")
    add = ("pm-bench run --provider anthropic -o runs/my-model.json\n"
           "pm-bench run --provider openai --model <name> -o runs/other.json\n"
           "pm-bench leaderboard runs/*.json --out-dir site")
    main = (f'<main id="main" class="wrap">'
            f'<section><h2>Sector by sector</h2><p class="lead-in">Each category is a sector '
            f"with 20 tasks. Every score is computed by code from the reply: label F1, rank "
            f"correlation, set overlap, numeric tolerance and verbatim quote checks. No model "
            f'grades another model unless you add the optional judge.</p>'
            f'<div class="cats">{_sector_blocks(runs, cats)}</div></section>'
            f'<section><h2>Add your model</h2><p class="lead-in">Bring your own key. Each run '
            f"sends the 100 task prompts, and nothing else, to the provider you name. Results "
            f'are JSON files you can commit and merge.</p><code class="snippet">{e(add)}</code>'
            f'</section>'
            f'<section><h2>About these results</h2><dl class="method">'
            f'<dt>Entrants</dt><dd>{e(MOCK_NOTE if all_mock(runs) else _field_note(runs))}</dd>'
            f'<dt>Dataset</dt><dd>{e(runs[0]["dataset"]["source"] if runs else "")}, sha256 '
            f'<span class="mono">{e(runs[0]["dataset"]["sha256"] if runs else "")}</span>. '
            f"Synthetic but realistic tasks; gold labels are derived by construction or "
            f"hand-labelled with the reason recorded.</dd>"
            f"<dt>Total</dt><dd>The mean of the five sector scores, so every category weighs "
            f"the same. Ties break on fully correct tasks, then on name.</dd>"
            f"<dt>Reproduce</dt><dd>Same replies, same scores: the scorers are deterministic. "
            f"Model replies vary between runs, so record the date and settings with "
            f"your results.</dd></dl></section></main>")
    return _page(title, band + main + _footer(
        "Generated locally by pm-bench from run files. No data left this machine to make it."))


def _field_note(runs: list[dict[str, Any]]) -> str:
    real = [r for r in runs if not r["entrant"].get("mock")]
    dates = sorted({r.get("date") or "" for r in real} - {""})
    when = f" Run dates: {', '.join(dates)}." if dates else ""
    note = (f"{plural(len(real), 'entrant was', 'entrants were')} run by whoever produced these "
            f"files with their own key; pm-bench did not verify them.{when}")
    if any_mock(runs):
        note += " Mock baselines are rule scripts, not models."
    return note


# --------------------------------------------------------------------------- run report


def level(v: float) -> str:
    if v >= 0.999:
        return "l3"
    if v >= 0.5:
        return "l2"
    if v > 0:
        return "l1"
    return "l0"


def _laps(run: dict[str, Any], cats: list[str]) -> str:
    rows = []
    for c in cats:
        items = [i for i in run["items"] if i["category"] == c]
        cells = "".join(
            f'<i class="{level(i["score"])}" title="{e(i["id"])}: {round(100 * i["score"])}"></i>'
            for i in items)
        cs = run["summary"]["categories"][c]
        rows.append(f'<div class="lap"><div class="lab"><b>{e(cat_name(c))}</b>'
                    f'<small>{cs["passed"]} of {cs["n"]} fully correct</small></div>'
                    f'<div class="cells" role="img" aria-label="{e(cat_name(c))}: '
                    f'{cs["passed"]} of {cs["n"]} tasks fully correct">{cells}</div>'
                    f'<div class="total">{score(cs["score"])}</div></div>')
    ent = run["entrant"]
    return (f'<figure class="sheet" aria-label="Lap chart"><div class="sheet-head">'
            f'<b>Lap chart · {e(ent["name"])}</b><span>One square per task · '
            f'{e(_dataset_line([run]))}</span></div><div class="laps">{"".join(rows)}</div>'
            f'<figcaption class="sheet-foot"><span class="key"><i class="sq" '
            f'style="background:var(--l3)"></i>Fully correct</span><span class="key">'
            f'<i class="sq" style="background:var(--l2)"></i>Half or more</span>'
            f'<span class="key"><i class="sq" style="background:var(--l1)"></i>Some credit'
            f'</span><span class="key"><i class="sq" style="background:var(--l0);box-shadow:'
            f'inset 0 0 0 1px var(--l0-edge)"></i>Nothing</span></figcaption></figure>')


def _task_table(run: dict[str, Any], cats: list[str]) -> str:
    rows = []
    for c in cats:
        items = [i for i in run["items"] if i["category"] == c]
        cs = run["summary"]["categories"][c]
        rows.append(f'<tr class="grp"><td colspan="4">{e(cat_name(c))}<span>'
                    f'{score(cs["score"])} · {cs["passed"]} of {cs["n"]} fully correct</span>'
                    f"</td></tr>")
        for i in items:
            rows.append(f'<tr><td class="mono">{e(i["id"])}</td><td class="t">{e(i["title"])}'
                        f'</td><td class="num"><span class="mark {level(i["score"])}"></span>'
                        f'{round(100 * i["score"])}</td><td class="d">{e(i["detail"])}</td></tr>')
    return (f'<div class="scroll"><table class="tasks"><thead><tr><th scope="col">Task</th>'
            f'<th scope="col">Title</th><th class="num" scope="col">Score</th>'
            f'<th scope="col">What happened</th></tr></thead><tbody>{"".join(rows)}</tbody>'
            f"</table></div>")


@enhance_report
def render_run(run: dict[str, Any]) -> str:
    title, hero = run_title(run)
    cats = run_categories([run])
    s = run["summary"]
    figs = [(score(s["total"]), "total of 100"), (f"{s['passed']}", f"of {s['tasks']} fully "
                                                  "correct")]
    sw = strengths(run)
    if sw:
        figs.append((score(s["categories"][sw[0]]["score"]), f"best: {cat_name(sw[0])}"))
    figs.append((str(s["unparsed"]), "replies without valid JSON"))
    if "median_latency_ms" in s:
        figs.append((f"{s['median_latency_ms'] / 1000:.1f}s", "median reply time"))
    ent = run["entrant"]
    meta = f"{TOOL} run · {ent.get('label') or ent['name']}"
    if run.get("date"):
        meta += f" · {run['date']}"
    mock = ""
    if ent.get("mock"):
        mock = (f'<p class="note"><b>Mock baseline, not a model.</b> {e(MOCK_DETAIL)}</p>')
    band = (f'<div class="chq" aria-hidden="true"></div><header class="band"><div class="wrap">'
            f'<p class="meta">{e(meta)}</p><h1>{_headline(title, hero)}</h1>'
            f'<p class="context">{e(run_context(run))}</p>{_figs(figs)}{_laps(run, cats)}'
            f"{mock}</div></header>")
    main = (f'<main id="main" class="wrap"><section><h2>Every task</h2>'
            f'<p class="lead-in">Scores are out of 100 per task. "What happened" is the '
            f"scorer's own note: which labels were missed, where the ranking went wrong, which "
            f"quotes were not verbatim.</p>{_task_table(run, cats)}</section>"
            f'<section><h2>How this was scored</h2><dl class="method">'
            + "".join(f"<dt>{e(BY_ID[c].name)}</dt><dd>{e(BY_ID[c].scorer)}</dd>" for c in cats)
            + f'<dt>Dataset</dt><dd>{e(run["dataset"]["source"])}, sha256 <span class="mono">'
            f'{e(run["dataset"]["sha256"])}</span></dd></dl></section></main>')
    return _page(title, band + main + _footer(
        "Generated locally by pm-bench from a run file. Replies are stored in the JSON, not "
        "in this page."))
