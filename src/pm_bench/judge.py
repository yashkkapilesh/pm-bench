"""Optional LLM-as-judge (``--judge``) for the one free-text field: the PRD ``top_fix``.

Fixed prompt, temperature 0, a 1 to 5 grade. The grade is reported next to the deterministic
score and never changes it. What is sent: the PRD task prompt, the gold primary flaw, and the
candidate's one-sentence fix.
"""

from __future__ import annotations

import re
from typing import Any

from .parse import extract_json
from .providers import Provider, ProviderError

JUDGE_PROMPT = """You grade one sentence written by a product manager.

The PRD below has this most serious flaw: {flaw}.
The candidate's one-sentence fix is: "{fix}"

Grade the fix from 1 to 5:
5 = fixes that exact flaw concretely (names what to add, with specifics)
4 = fixes that flaw but stays generic
3 = partly addresses it or mixes in other issues
2 = addresses a different, minor flaw
1 = empty, wrong or harmful

PRD:
{prd}

Answer with JSON only: {{"grade": 1-5, "reason": "under 20 words"}}"""


def judge_run(run: dict[str, Any], tasks: dict[str, dict[str, Any]], judge: Provider) -> None:
    grades = []
    for item in run["items"]:
        task = tasks.get(item["id"])
        if not task or not task.get("rubric"):
            continue
        ans = extract_json(item.get("reply", "")) or {}
        fix = str(ans.get(task["rubric"].get("field", "top_fix"), ""))[:400]
        prd = task["prompt"].split('PRD:\n"""', 1)[-1].split('"""', 1)[0]
        prompt = JUDGE_PROMPT.format(flaw=task["gold"].get("primary", ""),
                                     fix=fix.replace('"', "'"), prd=prd)
        try:
            reply = judge.complete(prompt, {"id": item["id"], "kind": "judge"})
        except ProviderError as exc:
            item["judge"] = {"error": str(exc)}
            continue
        obj = extract_json(reply.text) or {}
        m = re.search(r"[1-5]", str(obj.get("grade", "")))
        if not m:
            item["judge"] = {"error": "no grade"}
            continue
        g = int(m.group(0))
        grades.append(g)
        item["judge"] = {"grade": g, "reason": str(obj.get("reason", ""))[:200]}
    run["judge"] = {"provider": judge.name, "model": judge.model, "graded": len(grades),
                    "mean_grade": round(sum(grades) / len(grades), 2) if grades else None,
                    "note": "Informational only; not part of any score."}
