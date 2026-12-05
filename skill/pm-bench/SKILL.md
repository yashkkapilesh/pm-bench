---
name: pm-bench
description: Benchmark an LLM or agent on product-management tasks (PRD critique, RICE prioritisation, interview synthesis, metric reasoning, requirement quality) with deterministic scoring. Use when asked to "benchmark a model on PM work", "run pm-bench", "compare models for PMs", "score these replies on pm-bench" or "build a PM leaderboard".
---

# pm-bench

The numbers come from the CLI, which scores replies with code. You add commentary; you never
invent or adjust scores.

## Steps

1. Check the CLI: `pm-bench --version`. If missing: `pip install pm-bench`, or from a clone
   `PYTHONPATH=src python -m pm_bench`.
2. Pick the source:
   - Keyless demo: `pm-bench demo --out-dir pm-bench-out`
   - A model the user has a key for: `pm-bench run --provider anthropic|openai|ollama
     [--model NAME] -o runs/NAME.json --out-dir pm-bench-out`. Tell the user first that the
     100 task prompts will be sent to that provider.
   - Replies collected elsewhere: `pm-bench run --answers replies.jsonl --name NAME -o runs/NAME.json`
3. Merge runs: `pm-bench leaderboard runs/*.json --out-dir site`.
4. Read `pm-bench run ... --details` (or the run JSON) and write 4 to 6 bullets: the total,
   the strongest and weakest category, the pattern behind lost points (for example missed
   vague-acceptance flaws, wrong top pick when confidence matters, off-theme quotes), and one
   suggestion.

## Rules

- Mock baselines are not models. Never present their scores as model results.
- Do not claim results for a model you did not run.
- Point the user to the HTML report and the SVG card paths the CLI wrote.

## Fallback without the CLI

Explain the five categories and their scorers (see the README table) and offer to install it.
Do not estimate scores by hand.
