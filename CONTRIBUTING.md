# Contributing to pm-bench

Thanks for helping. pm-bench is stdlib-only Python 3.10+.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/pm-bench && cd pm-bench
python -m pip install -e ".[dev]"
ruff check .
python -m pytest -q
pm-bench validate
```

## Add or fix a task

Tasks live in `src/pm_bench/data/tasks.jsonl` but are **generated**: edit
`scripts/build_dataset.py` and run `python scripts/build_dataset.py`. Each task has `id`,
`category`, `kind` (`labels`, `ranking`, `subset`, `choice_quotes`, `numeric`), `prompt` and
`gold`. Hand-labelled tasks record the reason for the label (`gold.why`). Then run
`pm-bench validate` (every gold answer must score 100) and regenerate the examples:

```bash
pm-bench demo --out-dir examples/output -q
```

Synthetic content only: never paste real customer data or confidential documents.

## Add a scorer

Write a function `(task, answer) -> Score` in `src/pm_bench/scorers.py`, register it in
`SCORERS` under a new `kind`, add the gold key to `dataset._validate`, and teach the oracle in
`providers.py`. Add tests with a right answer, a wrong one and a malformed one.

## Add a provider

Subclass `providers._Http`, read the key from an environment variable, enforce HTTPS via
`check_url`, and test it with a fake transport (no real network in tests).

## Results

Do not commit results for real models to this repo. Publish them in your own repo with the
run JSON so anyone can recompute the scores.

## Demo GIF

`docs/demo.tape` records a terminal demo with [vhs](https://github.com/charmbracelet/vhs).
