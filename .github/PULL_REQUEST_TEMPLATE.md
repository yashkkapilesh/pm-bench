## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] Dataset changes go through `scripts/build_dataset.py`, and `pm-bench validate` passes
- [ ] New scorers or tasks come with tests (a right answer and a wrong one)
- [ ] If outputs changed: regenerated `examples/output/` (see CONTRIBUTING.md)
- [ ] No real model results added to the repo, and no runtime dependencies (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
