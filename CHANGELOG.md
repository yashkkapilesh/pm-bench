# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added
- Dataset of 100 synthetic PM tasks in 5 categories with gold labels, built reproducibly by
  `scripts/build_dataset.py`.
- Deterministic scorers: label F1 with rubric keywords, Kendall tau ranking, capacity sets,
  verbatim quote checks, numeric tolerance.
- Mock baselines (heuristic, keyword, random, naive, oracle) and stdlib HTTPS providers for
  Anthropic, OpenAI-compatible endpoints and Ollama; answers-file scoring; optional LLM judge.
- Static leaderboard HTML (timing sheet), per-run HTML report (lap chart), SVG share cards,
  terminal and Markdown output, shields.io badge.
- CLI commands `run`, `leaderboard`, `report`, `demo`, `tasks`, `validate`; GitHub Action;
  Agent Skill.
