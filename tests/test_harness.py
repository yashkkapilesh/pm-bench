import json

import pytest

from pm_bench import dataset, harness, judge, providers


@pytest.fixture(scope="module")
def ds():
    return dataset.load()


def test_baselines_are_ordered(ds):
    totals = {b: harness.run(providers.make("mock", b), ds.tasks, ds)["summary"]["total"]
              for b in providers.BASELINES}
    assert totals["heuristic"] > totals["keyword"] > totals["random"] > totals["naive"]


def test_runs_are_deterministic(ds):
    a = harness.run(providers.make("mock", "random"), ds.tasks, ds)
    b = harness.run(providers.make("mock", "random"), ds.tasks, ds)
    assert a == b and a["date"] is None


def test_unknown_provider():
    with pytest.raises(providers.ProviderError):
        providers.make("nope")
    with pytest.raises(providers.ProviderError):
        providers.make("mock", "nope")


def test_anthropic_needs_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(providers.ProviderError):
        providers.make("anthropic")


def test_anthropic_with_fake_transport(monkeypatch, ds):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    seen = {}

    def transport(url, headers, body):
        seen["url"], seen["body"] = url, body
        return {"content": [{"type": "text", "text": '{"value": 1}'}],
                "usage": {"input_tokens": 5, "output_tokens": 3}}

    p = providers.make("anthropic", "m", transport=transport)
    r = harness.run(p, dataset.select(ds, ["metrics"], 1), ds)
    assert seen["url"].startswith("https://api.anthropic.com")
    assert seen["body"]["temperature"] == 0
    assert r["items"][0]["output_tokens"] == 3 and not r["entrant"]["mock"]


def test_openai_base_url_and_errors(monkeypatch, ds):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")

    def boom(url, headers, body):
        assert url == "https://example.test/v1/chat/completions"
        raise providers.ProviderError("down")

    p = providers.make("openai", "m", transport=boom)
    r = harness.run(p, dataset.select(ds, ["metrics"], 1), ds)
    assert r["items"][0]["error"] and r["summary"]["errors"] == 1


def test_http_refused():
    with pytest.raises(providers.ProviderError):
        providers.check_url("http://example.com/x")
    providers.check_url("http://localhost:11434/api/chat")


def test_answers_file(tmp_path, ds):
    f = tmp_path / "a.jsonl"
    t = ds.tasks[60]
    f.write_text(json.dumps({"id": t["id"], "reply": json.dumps({"value": t["gold"]["value"]})}))
    r = harness.run(harness.AnswersFile(f), [t], ds)
    assert r["summary"]["total"] == 100.0


def test_load_run_recomputes_summary(tmp_path, ds):
    r = harness.run(providers.make("mock", "naive"), ds.tasks, ds)
    r["summary"]["total"] = 99.9
    p = tmp_path / "r.json"
    harness.save_run(r, p)
    assert harness.load_run(p)["summary"]["total"] != 99.9


def test_load_run_rejects_garbage(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("[]")
    with pytest.raises(harness.RunError):
        harness.load_run(p)


def test_judge_is_informational(ds):
    class FakeJudge(providers.Provider):
        name, model = "fake", "j"

        def complete(self, prompt, task):
            return providers.Reply('{"grade": 4, "reason": "ok"}')

    tasks = dataset.select(ds, ["prd-critique"], 2)
    r = harness.run(providers.make("mock", "heuristic"), tasks, ds)
    before = r["summary"]["total"]
    judge.judge_run(r, {t["id"]: t for t in tasks}, FakeJudge())
    assert r["judge"]["mean_grade"] == 4 and r["summary"]["total"] == before
