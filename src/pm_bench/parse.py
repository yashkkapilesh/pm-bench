"""Pull the JSON answer out of a model reply (code fences, prose around it, trailing commas)."""

from __future__ import annotations

import json
import re
from typing import Any

MAX_REPLY = 64 * 1024
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)


def _objects(text: str) -> list[str]:
    """Balanced top-level ``{...}`` spans, honouring strings."""
    spans, depth, start, in_str, esc = [], 0, -1, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth:
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                spans.append(text[start: i + 1])
    return spans


def _loads(blob: str) -> dict[str, Any] | None:
    for candidate in (blob, re.sub(r",\s*([}\]])", r"\1", blob)):
        try:
            obj = json.loads(candidate)
        except (json.JSONDecodeError, RecursionError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def extract_json(reply: str | None) -> dict[str, Any] | None:
    """The first JSON object in ``reply``, or None. Never raises."""
    if not reply:
        return None
    text = reply[:MAX_REPLY]
    for blob in [*_FENCE.findall(text), text]:
        for span in _objects(blob):
            obj = _loads(span)
            if obj is not None:
                return obj
    return None
