"""Run a provider over tasks, score every reply and summarise the run.

A run is a plain JSON-serialisable dict, so results can be committed, diffed and merged into a
leaderboard without this package.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import __version__
from .dataset import BY_ID, CATEGORY_IDS, Dataset
from .parse import extract_json
from .providers import Provider, ProviderError, Reply
from .scorers import score

SCHEMA = 1
MAX_STORED_REPLY = 4000
MAX_RUN_BYTES = 16 * 1024 * 1024


class AnswersFile(Provider):
    """Score replies you collected elsewhere: JSONL lines of ``{"id": ..., "reply": "..."}``."""

    name = "file"

    def __init__(self, path: str | Path, label: str | None = None) -> None:
        p = Path(path)
        if p.stat().st_size > MAX_RUN_BYTES:
            raise ProviderError(f"{p}: answers file too large")
        self.replies: dict[str, str] = {}
        for n, line in enumerate(p.read_text("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                raise ProviderError(f"{p} line {n}: invalid JSON") from None
            if not isinstance(obj, dict) or "id" not in obj:
                raise ProviderError(f"{p} line {n}: expected an object with 'id' and 'reply'")
            reply = obj.get("reply", obj.get("answer", ""))
            self.replies[str(obj["id"])] = (reply if isinstance(reply, str)
                                            else json.dumps(reply))
        self.model = label or p.stem

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        return Reply(self.replies.get(task["id"], ""))


def run_task(provider: Provider, task: dict[str, Any]) -> dict[str, Any]:
    error = None
    try:
        reply = provider.complete(task["prompt"], task)
    except ProviderError as exc:
        reply, error = Reply(""), str(exc)
    answer = extract_json(reply.text)
    s = score(task, answer)
    item: dict[str, Any] = {
        "id": task["id"], "category": task["category"], "kind": task["kind"],
        "title": task.get("title", task["id"]), "score": round(s.value, 4), "passed": s.passed,
        "detail": error or s.detail, "parsed": answer is not None,
        "reply": reply.text[:MAX_STORED_REPLY],
    }
    if reply.latency_ms is not None:
        item["latency_ms"] = reply.latency_ms
    if reply.output_tokens is not None:
        item["output_tokens"] = reply.output_tokens
    if error:
        item["error"] = True
    return item


def summarise(items: list[dict[str, Any]]) -> dict[str, Any]:
    cats: dict[str, dict[str, Any]] = {}
    for cid in CATEGORY_IDS:
        mine = [i for i in items if i["category"] == cid]
        if not mine:
            continue
        cats[cid] = {"score": round(100 * sum(i["score"] for i in mine) / len(mine), 1),
                     "n": len(mine), "passed": sum(1 for i in mine if i["passed"])}
    total = round(sum(c["score"] for c in cats.values()) / len(cats), 1) if cats else 0.0
    lat = sorted(i["latency_ms"] for i in items if "latency_ms" in i)
    out: dict[str, Any] = {
        "total": total, "categories": cats, "tasks": len(items),
        "passed": sum(1 for i in items if i["passed"]),
        "unparsed": sum(1 for i in items if not i["parsed"]),
        "errors": sum(1 for i in items if i.get("error")),
    }
    if lat:
        out["median_latency_ms"] = lat[len(lat) // 2]
    return out


def run(provider: Provider, tasks: list[dict[str, Any]], dataset: Dataset, *,
        name: str | None = None, workers: int = 1, date: str | None = None,
        progress: Callable[[int, int], None] | None = None) -> dict[str, Any]:
    items: list[dict[str, Any]] = [{}] * len(tasks)
    done = 0

    def one(k: int) -> None:
        nonlocal done
        items[k] = run_task(provider, tasks[k])
        done += 1
        if progress:
            progress(done, len(tasks))

    if workers > 1 and not provider.mock:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(one, range(len(tasks))))
    else:
        for k in range(len(tasks)):
            one(k)
    return {
        "pm_bench": __version__, "schema": SCHEMA,
        "entrant": {"name": name or default_name(provider), "label": provider.label,
                    "provider": provider.name, "model": provider.model, "mock": provider.mock},
        "dataset": {"source": dataset.source, "sha256": dataset.sha256,
                    "tasks": len(dataset.tasks)},
        "date": None if provider.mock else date,
        "summary": summarise(items),
        "items": items,
    }


def default_name(provider: Provider) -> str:
    if provider.mock:
        return f"Mock {provider.model}"
    return provider.model or provider.name


def strengths(run_: dict[str, Any]) -> tuple[str, str] | None:
    """(best category id, worst category id), or None with fewer than two categories."""
    cats = run_["summary"]["categories"]
    if len(cats) < 2:
        return None
    order = sorted(cats, key=lambda c: (-cats[c]["score"], CATEGORY_IDS.index(c)))
    return order[0], order[-1]


# --------------------------------------------------------------------------- load / save


class RunError(ValueError):
    pass


def load_run(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if p.stat().st_size > MAX_RUN_BYTES:
        raise RunError(f"{p}: run file too large")
    try:
        obj = json.loads(p.read_text("utf-8"))
    except json.JSONDecodeError as exc:
        raise RunError(f"{p}: invalid JSON ({exc.msg})") from None
    if not isinstance(obj, dict) or "summary" not in obj or "entrant" not in obj:
        raise RunError(f"{p}: not a pm-bench run file")
    if not isinstance(obj.get("items"), list):
        raise RunError(f"{p}: run file has no items")
    for it in obj["items"]:
        if not isinstance(it, dict) or it.get("category") not in BY_ID:
            raise RunError(f"{p}: malformed item")
        it["score"] = float(it.get("score", 0))
    obj["summary"] = summarise(obj["items"])  # never trust stored totals
    return obj


def save_run(run_: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(run_, ensure_ascii=False, indent=1) + "\n", "utf-8")


def standings(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Runs ordered by total, then by passed tasks, then by name (stable and deterministic)."""
    return sorted(runs, key=lambda r: (-r["summary"]["total"], -r["summary"]["passed"],
                                       r["entrant"]["name"]))
