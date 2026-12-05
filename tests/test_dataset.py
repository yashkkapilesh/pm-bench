import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from pm_bench import dataset, harness, providers

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def ds():
    return dataset.load()


def test_100_tasks_20_per_category(ds):
    assert len(ds.tasks) == 100
    assert set(Counter(t["category"] for t in ds.tasks).values()) == {20}


def test_ids_unique(ds):
    assert len({t["id"] for t in ds.tasks}) == 100


def test_oracle_scores_100(ds):
    r = harness.run(providers.make("mock", "oracle"), ds.tasks, ds)
    assert r["summary"]["total"] == 100.0


def test_every_prd_label_used(ds):
    used = {lab for t in ds.tasks if t["category"] == "prd-critique" for lab in t["gold"]["labels"]}
    assert len(used) == 7


def test_metric_flaws_exclusive(ds):
    for t in ds.tasks:
        if t["category"] == "prd-critique":
            assert not {"no-metric", "vanity-metric"} <= set(t["gold"]["labels"])


def test_synthesis_gold_quotes_in_source(ds):
    for t in ds.tasks:
        if t["kind"] == "choice_quotes":
            assert len(t["gold"]["supporting"]) >= 4
            assert set(t["gold"]["supporting"]) <= set(t["source"])


def test_ranking_gold_is_rice_order(ds):
    for t in ds.tasks:
        if t["kind"] == "ranking":
            rows = providers._table(t["prompt"])
            order = sorted(rows, key=lambda r: -r["reach"] * r["impact"] * r["confidence"] / r["effort"])
            assert [r["id"] for r in order] == t["gold"]["ranking"]


def test_subset_gold_fits_capacity(ds):
    for t in ds.tasks:
        if t["kind"] == "subset":
            assert sum(t["efforts"][i] for i in t["gold"]["selected"]) <= t["capacity"]


def test_builder_is_reproducible():
    before = (ROOT / "src/pm_bench/data/tasks.jsonl").read_bytes()
    subprocess.run([sys.executable, str(ROOT / "scripts/build_dataset.py")], check=True,
                   capture_output=True)
    assert (ROOT / "src/pm_bench/data/tasks.jsonl").read_bytes() == before


def test_parse_rejects_bad_lines():
    with pytest.raises(dataset.DatasetError):
        dataset.parse("not json")
    bad = json.dumps({"id": "x", "category": "nope", "kind": "numeric", "prompt": "", "gold": {}})
    with pytest.raises(dataset.DatasetError):
        dataset.parse(bad)


def test_parse_rejects_duplicates():
    line = json.dumps({"id": "x", "category": "metrics", "kind": "numeric", "prompt": "p",
                       "gold": {"value": 1}})
    with pytest.raises(dataset.DatasetError, match="duplicate"):
        dataset.parse(line + "\n" + line)


def test_select_limit_and_category(ds):
    assert len(dataset.select(ds, limit=2)) == 10
    assert len(dataset.select(ds, ["metrics"])) == 20
    with pytest.raises(dataset.DatasetError):
        dataset.select(ds, ["bogus"])
