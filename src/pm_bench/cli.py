"""Command line: ``pm-bench run | leaderboard | report | demo | tasks | validate``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

from . import __version__
from .badge import badge_markdown
from .dataset import BY_ID, CATEGORY_IDS, DatasetError, load, select
from .harness import AnswersFile, RunError, load_run, run, save_run, standings
from .providers import BASELINES, MOCKS, ProviderError, make
from .report import (
    render_board_md,
    render_board_svg,
    render_board_text,
    render_leaderboard,
    render_run,
    render_run_md,
    render_run_svg,
    render_run_text,
)

EPILOG = """examples:
  pm-bench demo                                   keyless: run the four mock baselines
  pm-bench run --provider mock --model heuristic -o runs/heuristic.json
  pm-bench run --provider anthropic -o runs/mine.json --out-dir report
  pm-bench run --answers replies.jsonl --name "My agent" -o runs/agent.json
  pm-bench leaderboard runs/*.json --out-dir site
  pm-bench tasks --category metrics --show metric-003

Nothing leaves your machine unless you pass --provider anthropic|openai|ollama (or --judge).
Then only the task prompts are sent."""


def _color(args: argparse.Namespace) -> bool:
    if getattr(args, "no_color", False) or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _slug(text: str) -> str:
    s = "".join(ch.lower() if ch.isalnum() else "-" for ch in text)
    return "-".join(p for p in s.split("-") if p)[:60] or "run"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8", newline="\n")


def write_run_outputs(r: dict[str, Any], out_dir: Path, stem: str | None = None) -> list[Path]:
    stem = stem or _slug(r["entrant"]["name"])
    files = {
        f"{stem}.json": json.dumps(r, ensure_ascii=False, indent=1) + "\n",
        f"{stem}.html": render_run(r),
        f"{stem}.svg": render_run_svg(r),
        f"{stem}.md": render_run_md(r),
        f"{stem}.txt": render_run_text(r),
        f"{stem}.badge.md": badge_markdown(r) + "\n",
    }
    paths = []
    for name, text in files.items():
        _write(out_dir / name, text)
        paths.append(out_dir / name)
    return paths


def write_board_outputs(runs: list[dict[str, Any]], out_dir: Path) -> list[Path]:
    files = {
        "leaderboard.html": render_leaderboard(runs),
        "leaderboard.svg": render_board_svg(runs),
        "leaderboard.md": render_board_md(runs),
        "leaderboard.txt": render_board_text(runs),
    }
    if runs:
        files["leaderboard.badge.md"] = badge_markdown(runs[0]) + "\n"
    paths = []
    for name, text in files.items():
        _write(out_dir / name, text)
        paths.append(out_dir / name)
    return paths


# --------------------------------------------------------------------------- commands


def cmd_run(args: argparse.Namespace) -> int:
    ds = load(args.dataset)
    tasks = select(ds, args.category, args.limit, args.ids)
    if not tasks:
        print("pm-bench: no tasks match", file=sys.stderr)
        return 2
    if args.answers:
        provider = AnswersFile(args.answers, args.model)
    else:
        provider = make(args.provider, args.model, seed=args.seed)
    if not provider.mock and provider.name != "file" and not args.quiet:
        print(f"pm-bench: sending {len(tasks)} task prompts to {provider.name} "
              f"({provider.model}). Only the task prompts are sent; nothing else.",
              file=sys.stderr)

    def progress(done: int, total: int) -> None:
        if not args.quiet and sys.stderr.isatty() and not provider.mock:
            print(f"\r  {done}/{total}", end="" if done < total else "\n", file=sys.stderr)

    result = run(provider, tasks, ds, name=args.name, workers=args.workers,
                 date=date.today().isoformat(), progress=progress)
    if args.judge:
        from .judge import judge_run

        judge = make(args.judge, args.judge_model)
        if not args.quiet:
            print(f"pm-bench: sending PRD fixes to {judge.name} ({judge.model}) for the "
                  "optional judge grade (informational, not scored).", file=sys.stderr)
        judge_run(result, {t["id"]: t for t in tasks}, judge)
    if args.output:
        save_run(result, args.output)
    if args.out_dir:
        write_run_outputs(result, Path(args.out_dir))
    _emit_run(result, args)
    if args.fail_under is not None and result["summary"]["total"] < args.fail_under:
        print(f"pm-bench: total {result['summary']['total']:.1f} is under "
              f"--fail-under {args.fail_under}", file=sys.stderr)
        return 1
    return 0


def _emit_run(result: dict[str, Any], args: argparse.Namespace) -> None:
    if args.quiet:
        return
    fmt = args.format
    if fmt == "json":
        sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    elif fmt == "md":
        sys.stdout.write(render_run_md(result))
    else:
        sys.stdout.write(render_run_text(result, _color(args), args.details))


def _load_runs(paths: list[str]) -> list[dict[str, Any]]:
    return standings([load_run(p) for p in paths])


def cmd_leaderboard(args: argparse.Namespace) -> int:
    runs = _load_runs(args.runs)
    if args.out_dir:
        write_board_outputs(runs, Path(args.out_dir))
    if not args.quiet:
        if args.format == "md":
            sys.stdout.write(render_board_md(runs))
        elif args.format == "json":
            rows = [{"position": k, "name": r["entrant"]["name"], "mock": r["entrant"]["mock"],
                     **r["summary"]} for k, r in enumerate(runs, 1)]
            sys.stdout.write(json.dumps(rows, indent=1) + "\n")
        else:
            sys.stdout.write(render_board_text(runs, _color(args)))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    r = load_run(args.run)
    out = Path(args.out_dir)
    write_run_outputs(r, out, Path(args.run).stem if args.keep_name else None)
    if not args.quiet:
        sys.stdout.write(render_run_text(r, _color(args), args.details))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    ds = load()
    runs = [run(make("mock", b, seed=7), ds.tasks, ds) for b in BASELINES]
    runs = standings(runs)
    if args.out_dir:
        out = Path(args.out_dir)
        for r in runs:
            write_run_outputs(r, out / "runs", _slug(r["entrant"]["name"]))
        write_board_outputs(runs, out)
    if not args.quiet:
        sys.stdout.write(render_board_text(runs, _color(args)))
        if args.out_dir:
            print(f"\nwrote the leaderboard and {len(runs)} run reports to {args.out_dir}")
    return 0


def cmd_tasks(args: argparse.Namespace) -> int:
    ds = load(args.dataset)
    if args.show:
        task = next((t for t in ds.tasks if t["id"] == args.show), None)
        if not task:
            print(f"pm-bench: no task {args.show!r}", file=sys.stderr)
            return 2
        print(task["prompt"])
        if args.gold:
            print("\ngold: " + json.dumps(task["gold"], ensure_ascii=False))
        return 0
    tasks = select(ds, args.category)
    print(f"{ds.source}  sha256 {ds.sha256[:12]}  {len(ds.tasks)} tasks\n")
    for cid in CATEGORY_IDS:
        mine = [t for t in tasks if t["category"] == cid]
        if not mine:
            continue
        print(f"{BY_ID[cid].name} ({len(mine)})")
        for t in mine:
            title = t["title"] if len(t["title"]) <= 60 else t["title"][:59] + "…"
            print(f"  {t['id']:<12}{t['kind']:<15}{title}")
        print()
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    ds = load(args.dataset)
    oracle = run(MOCKS["oracle"](), ds.tasks, ds)
    bad = [i for i in oracle["items"] if not i["passed"]]
    counts = {c: len(v) for c, v in ds.by_category().items()}
    print(f"{ds.source}: {len(ds.tasks)} tasks, sha256 {ds.sha256}")
    print("  " + ", ".join(f"{c} {n}" for c, n in counts.items()))
    for w in ds.warnings:
        print(f"  warning: {w}")
    if bad:
        for i in bad:
            print(f"  error: gold answer for {i['id']} does not score 100 ({i['detail']})")
        return 1
    print("  every gold answer scores 100 with the deterministic scorers")
    return 0


# --------------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pm-bench", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG,
        description="An open benchmark of LLMs on product-management work: 100 tasks in 5 "
                    "categories, deterministic scorers, a static leaderboard.")
    p.add_argument("--version", action="version", version=f"pm-bench {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="command")

    def common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--no-color", action="store_true", help="plain terminal output")
        sp.add_argument("-q", "--quiet", action="store_true", help="print nothing to stdout")

    r = sub.add_parser("run", help="run a provider over the tasks and score it",
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    r.add_argument("--provider", default="mock",
                   help="mock (default), anthropic, openai or ollama")
    r.add_argument("--model", help="model name, or the mock baseline: "
                   + ", ".join(MOCKS) + " (default heuristic)")
    r.add_argument("--answers", metavar="FILE",
                   help="score replies collected elsewhere (JSONL: id, reply) instead of calling")
    r.add_argument("--name", help="display name on the leaderboard")
    r.add_argument("-o", "--output", metavar="FILE", help="write the run JSON here")
    r.add_argument("--out-dir", metavar="DIR", help="also write HTML, SVG, MD, TXT and badge")
    r.add_argument("--category", action="append", choices=CATEGORY_IDS,
                   help="only this category (repeatable)")
    r.add_argument("--ids", nargs="+", metavar="ID", help="only these task ids")
    r.add_argument("--limit", type=int, metavar="N", help="first N tasks of each category")
    r.add_argument("--dataset", metavar="FILE", help="a JSONL dataset instead of the bundled one")
    r.add_argument("--workers", type=int, default=1, help="parallel requests (HTTP providers)")
    r.add_argument("--seed", type=int, default=7, help="seed for the random baseline")
    r.add_argument("--judge", metavar="PROVIDER",
                   help="optional LLM judge for PRD fixes: anthropic, openai or ollama")
    r.add_argument("--judge-model", metavar="MODEL")
    r.add_argument("--format", choices=["text", "json", "md"], default="text")
    r.add_argument("--details", action="store_true", help="list every task that lost points")
    r.add_argument("--fail-under", type=float, metavar="N",
                   help="exit 1 when the total is under N (for CI)")
    common(r)
    r.set_defaults(func=cmd_run)

    lb = sub.add_parser("leaderboard", help="merge run files into a leaderboard")
    lb.add_argument("runs", nargs="+", metavar="RUN.json")
    lb.add_argument("--out-dir", metavar="DIR",
                    help="write leaderboard.html, .svg, .md, .txt and a badge")
    lb.add_argument("--format", choices=["text", "json", "md"], default="text")
    common(lb)
    lb.set_defaults(func=cmd_leaderboard)

    rep = sub.add_parser("report", help="render the HTML report, card and badge for a run")
    rep.add_argument("run", metavar="RUN.json")
    rep.add_argument("--out-dir", metavar="DIR", default=".")
    rep.add_argument("--keep-name", action="store_true",
                     help="name outputs after the run file instead of the entrant")
    rep.add_argument("--details", action="store_true")
    common(rep)
    rep.set_defaults(func=cmd_report)

    d = sub.add_parser("demo", help="keyless: run the four mock baselines and show the board")
    d.add_argument("--out-dir", metavar="DIR", help="write the leaderboard and run reports")
    common(d)
    d.set_defaults(func=cmd_demo)

    t = sub.add_parser("tasks", help="list the tasks, or print one prompt")
    t.add_argument("--category", action="append", choices=CATEGORY_IDS)
    t.add_argument("--show", metavar="ID", help="print this task's prompt")
    t.add_argument("--gold", action="store_true", help="with --show, also print the gold answer")
    t.add_argument("--dataset", metavar="FILE")
    t.set_defaults(func=cmd_tasks)

    v = sub.add_parser("validate", help="check a dataset and that every gold answer scores 100")
    v.add_argument("--dataset", metavar="FILE")
    v.set_defaults(func=cmd_validate)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args))
    except (DatasetError, RunError, ProviderError, OSError) as exc:
        print(f"pm-bench: {exc}", file=sys.stderr)
        return 2
