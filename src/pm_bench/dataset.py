"""The task set: loading, validation and a content hash that pins every result to a dataset."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

MAX_DATASET_BYTES = 8 * 1024 * 1024
KINDS = ("labels", "ranking", "subset", "choice_quotes", "numeric")


@dataclass(frozen=True)
class Category:
    id: str
    name: str
    short: str
    what: str
    scorer: str


CATEGORIES: tuple[Category, ...] = (
    Category("prd-critique", "PRD critique", "PRD",
             "Find every flaw in a short PRD from 7 labels, then write a fix for the worst one.",
             "Label F1 (80%) plus a rubric keyword check on the fix (20%)."),
    Category("prioritisation", "Prioritisation", "Prio",
             "Rank a backlog by RICE, or pick the best set that fits a capacity.",
             "Ranking: half top-1 match, half Kendall tau. Capacity: Jaccard overlap, 0 if over."),
    Category("synthesis", "Synthesis faithfulness", "Synth",
             "Pick the theme most participants raised and back it with two verbatim quotes.",
             "Right theme 60%; each quote 20%: half for being verbatim, half for supporting it."),
    Category("metrics", "Metric reasoning", "Metric",
             "Funnels, lift, churn, NPS, payback, LTV, NRR and blended rates.",
             "Numeric match within 1% relative (or 0.01 absolute)."),
    Category("requirements", "Requirement quality", "Req",
             "Label a requirement's defects from 5 labels, or none.",
             "Label F1; an empty answer scores 1 only when the requirement is clean."),
)
CATEGORY_IDS = tuple(c.id for c in CATEGORIES)
BY_ID = {c.id: c for c in CATEGORIES}


@dataclass
class Dataset:
    tasks: list[dict[str, Any]]
    source: str
    sha256: str
    warnings: list[str] = field(default_factory=list)

    def by_category(self) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {c: [] for c in CATEGORY_IDS}
        for t in self.tasks:
            out.setdefault(t["category"], []).append(t)
        return out


class DatasetError(ValueError):
    pass


def _validate(task: Any, line: int) -> dict[str, Any]:
    where = f"line {line}"
    if not isinstance(task, dict):
        raise DatasetError(f"{where}: each line must be a JSON object")
    for key in ("id", "category", "kind", "prompt", "gold"):
        if key not in task:
            raise DatasetError(f"{where}: missing '{key}'")
    if not isinstance(task["id"], str) or not task["id"]:
        raise DatasetError(f"{where}: 'id' must be a non-empty string")
    if task["category"] not in CATEGORY_IDS:
        raise DatasetError(f"{where}: unknown category {task['category']!r}")
    if task["kind"] not in KINDS:
        raise DatasetError(f"{where}: unknown kind {task['kind']!r}")
    gold = task["gold"]
    if not isinstance(gold, dict):
        raise DatasetError(f"{where}: 'gold' must be an object")
    need = {"labels": "labels", "ranking": "ranking", "subset": "selected",
            "choice_quotes": "choice", "numeric": "value"}[task["kind"]]
    if need not in gold:
        raise DatasetError(f"{where}: gold for kind {task['kind']} needs '{need}'")
    if task["kind"] == "choice_quotes" and not isinstance(task.get("source"), list):
        raise DatasetError(f"{where}: choice_quotes tasks need a 'source' list")
    if task["kind"] == "numeric" and not isinstance(gold["value"], int | float):
        raise DatasetError(f"{where}: numeric gold value must be a number")
    task.setdefault("title", task["id"])
    return task


def parse(text: str, source: str = "<string>") -> Dataset:
    if len(text.encode("utf-8")) > MAX_DATASET_BYTES:
        raise DatasetError(f"{source}: dataset larger than {MAX_DATASET_BYTES} bytes")
    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{source} line {n}: invalid JSON ({exc.msg})") from None
        task = _validate(obj, n)
        if task["id"] in seen:
            raise DatasetError(f"{source} line {n}: duplicate id {task['id']!r}")
        seen.add(task["id"])
        tasks.append(task)
    if not tasks:
        raise DatasetError(f"{source}: no tasks")
    digest = hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    ds = Dataset(tasks=tasks, source=source, sha256=digest)
    counts = {c: len(v) for c, v in ds.by_category().items()}
    ds.warnings = [f"category {c} has no tasks" for c, k in counts.items() if not k]
    return ds


def builtin_text() -> str:
    return resources.files("pm_bench").joinpath("data", "tasks.jsonl").read_text("utf-8")


def load(path: str | Path | None = None) -> Dataset:
    """Load the bundled dataset, or a JSONL file with the same schema."""
    if path is None:
        return parse(builtin_text(), "pm-bench v1 (bundled)")
    p = Path(path)
    if p.stat().st_size > MAX_DATASET_BYTES:
        raise DatasetError(f"{p}: dataset larger than {MAX_DATASET_BYTES} bytes")
    return parse(p.read_text("utf-8"), str(p))


def select(ds: Dataset, categories: list[str] | None = None, limit: int | None = None,
           ids: list[str] | None = None) -> list[dict[str, Any]]:
    """Filter tasks by category and id; ``limit`` keeps the first N of each category."""
    tasks = ds.tasks
    if categories:
        bad = [c for c in categories if c not in CATEGORY_IDS]
        if bad:
            raise DatasetError(f"unknown category: {', '.join(bad)} "
                               f"(choose from {', '.join(CATEGORY_IDS)})")
        tasks = [t for t in tasks if t["category"] in categories]
    if ids:
        want = set(ids)
        tasks = [t for t in tasks if t["id"] in want]
    if limit is not None:
        kept: dict[str, int] = {}
        out = []
        for t in tasks:
            if kept.get(t["category"], 0) < limit:
                kept[t["category"]] = kept.get(t["category"], 0) + 1
                out.append(t)
        tasks = out
    return tasks
