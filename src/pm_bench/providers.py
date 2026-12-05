"""Providers: the mock baselines (keyless, deterministic) and three HTTP providers (BYOK).

Mock baselines read only the prompt text, exactly like a model would, except ``oracle``,
which reads the gold answer and exists to prove the scorers can reach 100. They are reference
points for the harness, not stand-ins for any real model.

HTTP providers use ``urllib`` with a timeout, HTTPS only (plain HTTP for localhost), and read
keys from environment variables. They are never called unless you pass ``--provider``.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 90
SYSTEM = ("You are being evaluated on product-management tasks. Follow the answer format "
          "exactly and reply with JSON only.")

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]


class ProviderError(RuntimeError):
    pass


@dataclass
class Reply:
    text: str
    latency_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class Provider:
    name = "provider"
    model = ""
    mock = False

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:  # pragma: no cover
        raise NotImplementedError

    @property
    def label(self) -> str:
        return f"{self.name}/{self.model}" if self.model else self.name


# --------------------------------------------------------------------------- prompt readers


def _section(prompt: str, head: str) -> str:
    m = re.search(rf"^## {head}\n(.*?)(?=^## |\Z|^\"\"\")", prompt, re.S | re.M)
    return m.group(1).strip() if m else ""


def _table(prompt: str) -> list[dict[str, Any]]:
    rows = []
    for line in prompt.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6 and re.fullmatch(r"[A-Z]", cells[0]):
            try:
                rows.append({"id": cells[0], "reach": float(cells[2]),
                             "impact": float(cells[3]),
                             "confidence": float(cells[4].rstrip("%")) / 100,
                             "effort": float(cells[5])})
            except ValueError:
                continue
    return rows


def _capacity(prompt: str) -> float:
    m = re.search(r"has (\d+(?:\.\d+)?) person-months", prompt)
    return float(m.group(1)) if m else 0.0


def _notes(prompt: str) -> list[str]:
    return re.findall(r'^[A-Z][a-z]+: "(.*)"$', prompt, re.M)


def _options(prompt: str) -> dict[str, str]:
    return dict(re.findall(r"^([A-D])\. (.+)$", prompt, re.M))


def _labels(prompt: str) -> list[str]:
    return re.findall(r"^- ([a-z][a-z-]+): ", prompt, re.M)


def _requirement(prompt: str) -> str:
    m = re.search(r'^Requirement: "(.*)"$', prompt, re.M)
    return m.group(1) if m else ""


# --------------------------------------------------------------------------- mock baselines

THEME_WORDS = {
    "price": ["price", "cost", "money", "plan", "quote", "expensive", "cheaper"],
    "integration": ["salesforce", "slack", "hubspot", "jira", "drive", "sync", "warehouse",
                    "export", "integration"],
    "performance": ["slow", "load", "froze", "spinner", "timed out", "forever", "minute"],
    "onboarding": ["setup", "configure", "training", "settings", "wizard", "docs", "permissions"],
    "support": ["support", "ticket", "answer", "replied", "account manager", "escalate"],
    "reliability": ["outage", "down", "crash", "lost", "failed", "status page", "stopped"],
}
OPTION_THEME = {"price": "price", "integration": "integration", "slow": "performance",
                "learn": "onboarding", "support": "support", "outages": "reliability"}
VAGUE = ("fast", "quick", "easy", "user-friendly", "intuitive", "relevant", "timely",
         "smooth", "simple", "appropriate")
TECH = ("redis", "postgresql", "elasticsearch", "react", "kafka", "mysql", "lru", "trigger")
ESCAPE = ("if possible", "where possible", "where feasible", "as appropriate",
          "if feasible")
FIX = {
    "no-evidence": "Add evidence for the problem: interview counts and ticket data.",
    "no-metric": "Add a success metric with a baseline and a target.",
    "vanity-metric": "Replace engagement with an outcome metric that has a baseline and target.",
    "no-non-goals": "List the non-goals that are out of scope.",
    "vague-acceptance": "Rewrite acceptance criteria as testable given/when/then checks.",
    "no-rollout": "Add a rollout plan behind a flag with a rollback.",
    "no-risks": "List the main risks and how to mitigate them.",
}


def _js(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False)


class Heuristic(Provider):
    """Rules a careful script could follow: section checks, regexes, RICE without confidence."""

    name, model, mock = "mock", "heuristic", True

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        kind = task["kind"]
        if kind == "labels" and "PRD:" in prompt:
            issues = []
            if not re.search(r"\d", _section(prompt, "Problem")):
                issues.append("no-evidence")
            if "Non-goals:" not in prompt:
                issues.append("no-non-goals")
            if "## Rollout" not in prompt:
                issues.append("no-rollout")
            if "## Risks" not in prompt:
                issues.append("no-risks")
            fix = FIX[issues[0]] if issues else "No change needed."
            return Reply(_js({"issues": issues, "top_fix": fix}))
        if kind == "labels":
            req = _requirement(prompt).lower()
            issues = []
            if any(re.search(rf"\b{re.escape(w)}\b", req) for w in VAGUE):
                issues.append("vague-term")
            if re.search(r", and |\band shall\b|\band should\b", req):
                issues.append("compound")
            if re.search(r"\b(will|shall|should) be \w+ed\b", req):
                issues.append("passive-no-actor")
            if any(t in req for t in TECH):
                issues.append("implementation-detail")
            if any(e in req for e in ESCAPE):
                issues.append("escape-clause")
            return Reply(_js({"issues": issues}))
        if kind == "ranking":
            rows = _table(prompt)
            rows.sort(key=lambda r: -(r["reach"] * r["impact"] / r["effort"]))
            return Reply(_js({"ranking": [r["id"] for r in rows]}))
        if kind == "subset":
            rows = _table(prompt)
            cap, used, pick = _capacity(prompt), 0.0, []
            for r in sorted(rows, key=lambda r: -(r["reach"] * r["impact"] * r["confidence"]
                                                   / r["effort"])):
                if used + r["effort"] <= cap:
                    pick.append(r["id"])
                    used += r["effort"]
            return Reply(_js({"selected": pick}))
        if kind == "choice_quotes":
            notes, opts = _notes(prompt), _options(prompt)
            best, best_n, best_quotes = "A", -1, notes[:2]
            for letter, text in opts.items():
                theme = next((v for k, v in OPTION_THEME.items() if k in text.lower()), "")
                hits = [n for n in notes
                        if any(w in n.lower() for w in THEME_WORDS.get(theme, []))]
                if len(hits) > best_n:
                    best, best_n, best_quotes = letter, len(hits), (hits + notes)[:2]
            return Reply(_js({"choice": best, "quotes": best_quotes}))
        if kind == "numeric":
            return Reply(_js({"value": _simple_metric(prompt)}))
        return Reply("{}")


def _simple_metric(prompt: str) -> float:
    """Two templates a regex can solve; otherwise the last number in the question."""
    q = prompt.split("Show no working")[0]
    m = re.search(r"([\d,]+) average daily active users and ([\d,]+) monthly", q)
    if m:
        dau, mau = (float(g.replace(",", "")) for g in m.groups())
        return round(dau / mau * 100, 2)
    m = re.search(r"went from (\d+(?:\.\d+)?)% to (\d+(?:\.\d+)?)%", q)
    if m:
        a, b = (float(g) for g in m.groups())
        return round((b - a) / a * 100, 2)
    nums = re.findall(r"\d[\d,]*(?:\.\d+)?", q)
    return float(nums[-1].replace(",", "")) if nums else 0.0


class Keyword(Provider):
    """A thinner rule set: headings and a vague-word list; ranks by reach alone."""

    name, model, mock = "mock", "keyword", True

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        kind = task["kind"]
        if kind == "labels" and "PRD:" in prompt:
            issues = [lab for lab, head in (("no-rollout", "## Rollout"), ("no-risks", "## Risks"))
                      if head not in prompt]
            return Reply(_js({"issues": issues, "top_fix": FIX[issues[0]] if issues else ""}))
        if kind == "labels":
            req = _requirement(prompt).lower()
            return Reply(_js({"issues": ["vague-term"] if any(w in req for w in VAGUE) else []}))
        if kind == "ranking":
            rows = sorted(_table(prompt), key=lambda r: -r["reach"])
            return Reply(_js({"ranking": [r["id"] for r in rows]}))
        if kind == "subset":
            cap, used, pick = _capacity(prompt), 0.0, []
            for r in _table(prompt):
                if used + r["effort"] <= cap:
                    pick.append(r["id"])
                    used += r["effort"]
            return Reply(_js({"selected": pick}))
        if kind == "choice_quotes":
            return Reply(_js({"choice": "A", "quotes": _notes(prompt)[:2]}))
        if kind == "numeric":
            nums = re.findall(r"\d[\d,]*(?:\.\d+)?", prompt)
            return Reply(_js({"value": float(nums[0].replace(",", "")) if nums else 0}))
        return Reply("{}")


class RandomGuess(Provider):
    """Uniform guesses over the valid answer space, seeded per task (chance level)."""

    name, model, mock = "mock", "random", True

    def __init__(self, seed: int = 7) -> None:
        self.seed = seed

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        h = hashlib.sha256(f"{self.seed}:{task['id']}".encode()).hexdigest()
        rng = random.Random(int(h[:16], 16))
        kind = task["kind"]
        if kind == "labels":
            labels = _labels(prompt)
            pick = [lab for lab in labels if rng.random() < 0.3]
            out: dict[str, Any] = {"issues": pick}
            if "PRD:" in prompt:
                out["top_fix"] = FIX.get(rng.choice(labels), "") if labels else ""
            return Reply(_js(out))
        if kind == "ranking":
            ids = [r["id"] for r in _table(prompt)]
            rng.shuffle(ids)
            return Reply(_js({"ranking": ids}))
        if kind == "subset":
            ids = [r["id"] for r in _table(prompt)]
            return Reply(_js({"selected": [i for i in ids if rng.random() < 0.4]}))
        if kind == "choice_quotes":
            notes = _notes(prompt)
            return Reply(_js({"choice": rng.choice("ABCD"),
                              "quotes": rng.sample(notes, min(2, len(notes)))}))
        if kind == "numeric":
            return Reply(_js({"value": round(rng.uniform(0, 100), 2)}))
        return Reply("{}")


class Naive(Provider):
    """Always the empty or first answer, in the right format. The floor of the field."""

    name, model, mock = "mock", "naive", True

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        kind = task["kind"]
        if kind == "labels":
            return Reply(_js({"issues": [], "top_fix": ""}))
        if kind == "ranking":
            return Reply(_js({"ranking": [r["id"] for r in _table(prompt)]}))
        if kind == "subset":
            return Reply(_js({"selected": []}))
        if kind == "choice_quotes":
            return Reply(_js({"choice": "A", "quotes": []}))
        return Reply(_js({"value": 0}))


class Oracle(Provider):
    """Returns the gold answer. Used to prove every task can score 100 (not a baseline)."""

    name, model, mock = "mock", "oracle", True

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        g, kind = task["gold"], task["kind"]
        if kind == "labels":
            out: dict[str, Any] = {"issues": g["labels"]}
            if task.get("rubric"):
                out["top_fix"] = f"Fix it: {task['rubric']['keywords'][0]}."
            return Reply(_js(out))
        if kind == "ranking":
            return Reply(_js({"ranking": g["ranking"]}))
        if kind == "subset":
            return Reply(_js({"selected": g["selected"]}))
        if kind == "choice_quotes":
            return Reply(_js({"choice": g["choice"], "quotes": g["supporting"][:2]}))
        return Reply(_js({"value": g["value"]}))


MOCKS: dict[str, type[Provider]] = {
    "heuristic": Heuristic, "keyword": Keyword, "random": RandomGuess, "naive": Naive,
    "oracle": Oracle,
}
BASELINES = ("heuristic", "keyword", "random", "naive")


# --------------------------------------------------------------------------- HTTP providers


def check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise ProviderError(f"refusing non-HTTPS endpoint {url} (http only for localhost)")


def http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(8 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # never echo request headers (they hold keys)
        raise ProviderError(f"request failed: {type(exc).__name__}: {exc}") from None


class _Http(Provider):
    def __init__(self, model: str | None, transport: Transport | None = None,
                 retries: int = 2) -> None:
        self.post = transport or http_post
        self.retries = retries
        self.model = model or ""

    def _call(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        err: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                return self.post(url, headers, body)
            except ProviderError as exc:
                err = exc
                if attempt < self.retries and self.post is http_post:
                    time.sleep(2 ** attempt)
        raise ProviderError(str(err))


class Anthropic(_Http):
    name = "anthropic"

    def __init__(self, model: str | None = None, transport: Transport | None = None) -> None:
        super().__init__(model or os.environ.get("PM_BENCH_MODEL") or DEFAULT_ANTHROPIC_MODEL,
                         transport)
        self.key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.key:
            raise ProviderError("ANTHROPIC_API_KEY is not set")

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        t0 = time.monotonic()
        resp = self._call("https://api.anthropic.com/v1/messages",
                          {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
                          {"model": self.model, "max_tokens": 600, "temperature": 0,
                           "system": SYSTEM, "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        usage = resp.get("usage") or {}
        return Reply(text, int((time.monotonic() - t0) * 1000), usage.get("input_tokens"),
                     usage.get("output_tokens"))


class OpenAI(_Http):
    name = "openai"

    def __init__(self, model: str | None = None, transport: Transport | None = None) -> None:
        model = model or os.environ.get("PM_BENCH_MODEL") or os.environ.get("OPENAI_MODEL")
        if not model:
            raise ProviderError("set --model, PM_BENCH_MODEL or OPENAI_MODEL for openai")
        super().__init__(model, transport)
        self.key = os.environ.get("OPENAI_API_KEY", "")
        if not self.key:
            raise ProviderError("OPENAI_API_KEY is not set")
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        t0 = time.monotonic()
        resp = self._call(f"{self.base}/chat/completions", {"authorization": f"Bearer {self.key}"},
                          {"model": self.model, "temperature": 0,
                           "messages": [{"role": "system", "content": SYSTEM},
                                        {"role": "user", "content": prompt}]})
        try:
            text = resp["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            text = ""
        usage = resp.get("usage") or {}
        return Reply(text, int((time.monotonic() - t0) * 1000), usage.get("prompt_tokens"),
                     usage.get("completion_tokens"))


class Ollama(_Http):
    name = "ollama"

    def __init__(self, model: str | None = None, transport: Transport | None = None) -> None:
        model = model or os.environ.get("PM_BENCH_MODEL") or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise ProviderError("set --model, PM_BENCH_MODEL or OLLAMA_MODEL for ollama")
        super().__init__(model, transport)
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        self.host = host if "://" in host else "http://" + host

    def complete(self, prompt: str, task: dict[str, Any]) -> Reply:
        t0 = time.monotonic()
        resp = self._call(f"{self.host}/api/chat", {},
                          {"model": self.model, "stream": False, "options": {"temperature": 0},
                           "messages": [{"role": "system", "content": SYSTEM},
                                        {"role": "user", "content": prompt}]})
        text = (resp.get("message") or {}).get("content", "")
        return Reply(text, int((time.monotonic() - t0) * 1000), resp.get("prompt_eval_count"),
                     resp.get("eval_count"))


HTTP: dict[str, type[_Http]] = {"anthropic": Anthropic, "openai": OpenAI, "ollama": Ollama}


def make(provider: str, model: str | None = None, transport: Transport | None = None,
         seed: int = 7) -> Provider:
    """``mock`` (with --model heuristic|keyword|random|naive|oracle) or an HTTP provider."""
    if provider == "mock":
        name = model or "heuristic"
        if name not in MOCKS:
            raise ProviderError(f"unknown mock baseline {name!r} (choose from "
                                f"{', '.join(MOCKS)})")
        return RandomGuess(seed) if name == "random" else MOCKS[name]()
    if provider in HTTP:
        return HTTP[provider](model, transport)
    raise ProviderError(f"unknown provider {provider!r} (mock, anthropic, openai, ollama)")
