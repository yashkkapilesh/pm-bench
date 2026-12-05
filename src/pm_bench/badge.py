"""shields.io static badge: 'pm-bench | 70.1/100 · mock'."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote


def color_for(total: float) -> str:
    for cut, colour in ((85, "brightgreen"), (70, "green"), (55, "yellowgreen"), (40, "yellow"),
                        (25, "orange")):
        if total >= cut:
            return colour
    return "red"


def message(run: dict[str, Any]) -> str:
    msg = f"{run['summary']['total']:.1f}/100"
    return msg + " · mock" if run["entrant"].get("mock") else msg


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(run: dict[str, Any]) -> str:
    return (f"https://img.shields.io/badge/{_esc('pm-bench')}-{_esc(message(run))}-"
            f"{color_for(run['summary']['total'])}")


def badge_markdown(run: dict[str, Any], link: str = "") -> str:
    img = f"![pm-bench: {message(run)}]({badge_url(run)})"
    return f"[{img}]({link})" if link else img
