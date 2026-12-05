import re

import pytest

from pm_bench import cli, dataset, harness, providers
from pm_bench.badge import badge_url, color_for
from pm_bench.report import (
    render_board_md,
    render_board_svg,
    render_board_text,
    render_leaderboard,
    render_run,
    render_run_svg,
    render_run_text,
)
from pm_bench.report.common import fit_headline, truncate, wrap

EVIL = '<script>alert("x")</script>'


@pytest.fixture(scope="module")
def runs():
    ds = dataset.load()
    rs = [harness.run(providers.make("mock", b), ds.tasks, ds) for b in providers.BASELINES]
    rs[1]["entrant"]["name"] = EVIL
    return harness.standings(rs)


def test_html_escapes_and_has_csp(runs):
    for page in (render_leaderboard(runs), render_run(runs[1])):
        assert "<script>" not in page
        assert "default-src 'none'" in page and "font-src data:" in page


def test_html_says_no_real_results(runs):
    assert "No real model results" in render_leaderboard(runs)


def test_svg_card_size_and_escaping(runs):
    for svg in (render_board_svg(runs), render_run_svg(runs[1])):
        assert 'width="1200" height="630"' in svg
        assert "<script>" not in svg and "http://" not in svg.replace(
            'xmlns="http://www.w3.org/2000/svg"', "")


def test_terminal_fits_80_columns(runs):
    for txt in (render_board_text(runs), render_run_text(runs[0], details=True)):
        assert max(len(line) for line in txt.splitlines()) <= 80


def test_terminal_color_only_when_asked(runs):
    assert "\033[" not in render_board_text(runs)
    assert "\033[" in render_board_text(runs, color=True)


def test_markdown_table(runs):
    md = render_board_md(runs)
    assert md.count("| 1 |") == 1 and "(mock)" in md


def test_badge(runs):
    assert badge_url(runs[0]).startswith("https://img.shields.io/badge/pm--bench-")
    assert color_for(90) == "brightgreen" and color_for(5) == "red"


def test_truncate_and_wrap():
    assert truncate("abcdef", 4) == "abc…"
    assert wrap("one two three four", 9, 2)[-1].endswith("…")


def test_fit_headline_shrinks():
    size, lines = fit_headline("A fairly long headline for a card", 300, (56, 40, 24), 2)
    assert size < 56 and len(lines) <= 2


def test_cli_demo_writes_outputs(tmp_path, capsys):
    assert cli.main(["demo", "--out-dir", str(tmp_path), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Mock heuristic leads" in out
    assert (tmp_path / "leaderboard.html").exists()
    assert len(list((tmp_path / "runs").glob("*.json"))) == 4


def test_cli_run_and_leaderboard(tmp_path, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert cli.main(["run", "--model", "naive", "-o", str(a), "-q"]) == 0
    assert cli.main(["run", "--model", "keyword", "-o", str(b), "-q"]) == 0
    assert cli.main(["leaderboard", str(a), str(b), "--format", "md"]) == 0
    assert re.search(r"\| 1 \| Mock keyword", capsys.readouterr().out)


def test_cli_fail_under(capsys):
    assert cli.main(["run", "--model", "naive", "-q", "--fail-under", "50"]) == 1


def test_cli_validate_and_tasks(capsys):
    assert cli.main(["validate"]) == 0
    assert cli.main(["tasks", "--show", "req-001", "--gold"]) == 0
    assert "gold:" in capsys.readouterr().out


def test_cli_bad_input_exit_2(tmp_path, capsys):
    p = tmp_path / "x.json"
    p.write_text("{")
    assert cli.main(["leaderboard", str(p)]) == 2
