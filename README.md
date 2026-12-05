# pm-bench

pm-bench is an open benchmark of LLMs on product-management work: 100 tasks across PRD critique,
prioritisation, synthesis faithfulness, metric reasoning and requirement quality, scored by code.
It is for PMs choosing AI tools, labs that want a PM-shaped eval, and builders of PM agents.

[![CI](https://github.com/yashkkapilesh/pm-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/pm-bench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
![pm-bench: 69.5/100 · mock](https://img.shields.io/badge/pm--bench-69.5%2F100%20%C2%B7%20mock-yellowgreen)

![Share card: the mock heuristic baseline leads the field at 69.5 of 100, with the timing sheet](examples/output/leaderboard.svg)

![The leaderboard: the finding on a slate field under a chequered band, and the timing sheet with medals and sector scores](docs/leaderboard.png)

> **No real model results are included.** Every entrant in this repo is a mock baseline: a
> rule script, a random guesser or an empty answerer. They exist so the harness, scorers and
> reports can be checked without a key. Run your own models with `--provider`.

## What's New

- **v0.1.0 (2026-12-05)**: first release. 100-task dataset in 5 categories, deterministic
  scorers, mock baselines, Anthropic / OpenAI-compatible / Ollama providers over stdlib HTTPS,
  answers-file scoring, optional LLM judge, static leaderboard, per-run report, SVG cards,
  badge, GitHub Action and Agent Skill. See [CHANGELOG](CHANGELOG.md).

## Why

General benchmarks say little about whether a model can find the missing rollout plan in a
PRD, rank a backlog by RICE without fumbling confidence, count themes in interview notes instead
of following the loudest quote, or tell percentage points from percent. pm-bench asks exactly
those questions, with answers that can be checked by code, so the same reply always gets the
same score.

## Quickstart

```bash
pipx install pm-bench                 # or: pip install pm-bench   (Python 3.10+, zero dependencies)
pm-bench demo                         # keyless: the four mock baselines on all 100 tasks
ANTHROPIC_API_KEY=... pm-bench run --provider anthropic -o runs/mine.json --out-dir report
pm-bench leaderboard runs/*.json --out-dir site
```

From source:

```bash
git clone https://github.com/yashkkapilesh/pm-bench && cd pm-bench
pip install -e .
pm-bench demo --out-dir out
# or without installing:
PYTHONPATH=src python -m pm_bench demo
```

## Sample output

Real output of `pm-bench demo --no-color`:

```text
pm-bench leaderboard  dataset 5a3174de  100 tasks

Mock heuristic leads at 69.5 of 100
4 entrants on 100 product-management tasks. 37.5 points clear of Mock keyword.
Every entrant here is a mock baseline, not a model.

  Pos  Entrant          Total     Gap    PRD   Prio  Synth Metric    Req  Passed
  P1   Mock heuristic    69.5  Leader   66.7   90.2   80.0   20.0   90.7  52/100
  P2   Mock keyword      32.0   -37.5   28.7   41.2   46.0    0.0   44.2  14/100
  P3   Mock random       22.8   -46.7   21.0   19.1   38.5    0.0   35.2   4/100
  P4   Mock naive        11.6   -57.9    0.0   17.8   15.0    0.0   25.0   6/100

Mock baselines only. No real model results are included. These entrants are rule
scripts and random guessers that ship with pm-bench, so the harness and reports
can be checked without a key.
```

Committed outputs: [leaderboard HTML](examples/output/leaderboard.html),
[card](examples/output/leaderboard.svg), [Markdown](examples/output/leaderboard.md), and per
baseline a run JSON, HTML report, card, text and badge in [examples/output/runs](examples/output/runs).

The leaderboard is a race timing sheet: positions, totals, gap to the leader, one sector per
category, medals for the podium and violet for the best score in each sector. The run report is
a lap chart with one square per task, then every task with the scorer's own note on what went
wrong. No JavaScript, light and dark.

## Why not an LLM-graded eval or a vendor leaderboard?

Most PM "evals" ask a model to grade another model's essay, which drifts with the grader and
can't be reproduced. Vendor leaderboards are run by the people being ranked. pm-bench keeps the
grading in code you can read, the data in a file you can audit, and the results in JSON you
produce yourself. An LLM judge exists, but only as an extra column that never changes a score.

## How scoring works

| Category | 20 tasks each | Scorer (deterministic) |
|---|---|---|
| PRD critique | Find every flaw in a short PRD using 7 labels (no-evidence, no-metric, vanity-metric, no-non-goals, vague-acceptance, no-rollout, no-risks), then write a fix for the worst | Label F1 (80%) plus a rubric keyword check on the fix (20%) |
| Prioritisation | Rank 4 to 5 items by RICE, or choose the best set within a capacity | Ranking: 50% top-1, 50% Kendall tau. Capacity: Jaccard overlap, 0 if over capacity |
| Synthesis faithfulness | Pick the theme most participants raised (one loud voice is a trap) and cite two quotes | Right theme 60%; each quote 10% for being verbatim, 10% for supporting the theme |
| Metric reasoning | Funnels, lift, compounding churn, NPS, CAC payback, stickiness, LTV, points vs percent, NRR, blended rates | Within 1% relative (or 0.01 absolute) |
| Requirement quality | Label defects: vague-term, compound, passive-no-actor, implementation-detail, escape-clause, or none | Label F1; an empty answer scores only when the requirement is clean |

The total is the mean of the five category scores. Replies are parsed leniently (code fences,
prose, trailing commas); a reply with no JSON scores 0 and is counted separately.

**Gold labels.** The tasks are synthetic but written to be realistic, and built by
[`scripts/build_dataset.py`](scripts/build_dataset.py). PRDs are assembled from sections, so
the flaws are known by construction. RICE orders and optimal sets are computed, with near-ties
removed. Theme counts are counted. Requirement labels are hand-written, each with its reason in
the task's `gold.why`. `pm-bench validate` checks that every gold answer scores 100.

**Mock baselines.** `heuristic` (section checks, regexes, RICE without confidence), `keyword`
(headings and a vague-word list), `random` (seeded guesses), `naive` (empty answers), plus
`oracle` (the gold answers, to prove the ceiling). They read only the prompt, like a model.

## Bring your own model

| Provider | Env vars | Notes |
|---|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` | default model built in; override with `--model` or `PM_BENCH_MODEL` |
| `openai` | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | any OpenAI-compatible endpoint |
| `ollama` | `OLLAMA_HOST`, `OLLAMA_MODEL` | local, plain HTTP allowed for localhost |
| `--answers FILE` | none | score replies you collected elsewhere: JSONL `{"id", "reply"}` |

Temperature 0, JSON-only system prompt, `--workers N` for parallel requests, `--category`,
`--limit` and `--ids` to run a slice. `--judge anthropic` adds a 1 to 5 grade for the PRD
fixes, reported next to the score and never in it. `--fail-under N` exits 1 for CI.

## Install as an agent skill

- **Claude Code**: `cp -r skill/pm-bench ~/.claude/skills/`
- **Codex, Cursor, Gemini CLI**: point the agent at [`skill/pm-bench/SKILL.md`](skill/pm-bench/SKILL.md).

The skill runs the CLI for the numbers, then writes commentary on where the entrant lost points.

## GitHub Action

```yaml
- uses: yashkkapilesh/pm-bench@v0.1.0
  with:
    answers: bench/replies.jsonl   # or leave empty and set baseline: heuristic
    fail-under: "60"
```

Full workflow: [examples/github-workflow.yml](examples/github-workflow.yml).

## Privacy

Nothing leaves your machine unless you pass `--provider anthropic|openai|ollama` or `--judge`.
Then the only text sent is the task prompts from the dataset (and, for the judge, the PRD, its
main flaw and the candidate's fix). Keys are read from environment variables and never written
to run files, logs or reports. Reports are generated locally and contain no scripts.

## Configuration

| Flag / variable | Meaning |
|---|---|
| `--dataset FILE` | your own JSONL with the same schema (`pm-bench validate --dataset FILE`) |
| `--name` | display name on the leaderboard |
| `--out-dir` | write HTML, SVG, Markdown, text and badge next to the JSON |
| `--format text\|json\|md` | stdout format |
| `NO_COLOR` | plain terminal output |

## Roadmap

- More tasks per category and a held-out split
- Pass@k and cost-per-point columns
- Multilingual PRDs
- A rubric-guided judge calibrated against human grades

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md): how to add a task, a category or a scorer. Record a demo
GIF with [vhs](https://github.com/charmbracelet/vhs) from [`docs/demo.tape`](docs/demo.tape).

## Part of the PM tools family

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint)
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner)
- [pulse](https://github.com/yashkkapilesh/pulse)
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy)
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot)
- [prdroast](https://github.com/yashkkapilesh/prdroast)
- [reqlint](https://github.com/yashkkapilesh/reqlint)
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge)
- [receipts](https://github.com/yashkkapilesh/receipts)
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle)
- [spec-drift](https://github.com/yashkkapilesh/spec-drift)
- [trace-graph](https://github.com/yashkkapilesh/trace-graph)
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate)
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector)
- [premortem](https://github.com/yashkkapilesh/premortem)
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine)
- [statusd](https://github.com/yashkkapilesh/statusd)
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger)
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt)
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar)
- [exec-lens](https://github.com/yashkkapilesh/exec-lens)
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity)
- [track-audit](https://github.com/yashkkapilesh/track-audit)
- [metric-tree](https://github.com/yashkkapilesh/metric-tree)
- [launch-gate](https://github.com/yashkkapilesh/launch-gate)
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review)
- [screen2process](https://github.com/yashkkapilesh/screen2process)
- [uat-runner](https://github.com/yashkkapilesh/uat-runner)
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist)
- [change-impact](https://github.com/yashkkapilesh/change-impact)
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped)
- **pm-bench** (this repo)
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily)
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym)
- [product-md](https://github.com/yashkkapilesh/product-md)

If pm-bench is useful to you, a star helps other PMs find it.

## Licence

MIT, see [LICENSE](LICENSE). Bundled fonts: Schibsted Grotesk and JetBrains Mono, both under the
SIL Open Font License ([OFL-SchibstedGrotesk.txt](src/pm_bench/assets/fonts/OFL-SchibstedGrotesk.txt),
[OFL-JetBrainsMono.txt](src/pm_bench/assets/fonts/OFL-JetBrainsMono.txt)).
