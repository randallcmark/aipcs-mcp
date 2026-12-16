"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: isolated stdio measurements."""

import json

import anyio
import pytest
from measure_context import difference, measure, totals


@pytest.mark.requires_sqlite
def test_context_report_preserves_results_and_counts_one_projection() -> None:
    samples = anyio.run(measure)
    sizes = totals(samples, lambda text: len(text.encode()))
    assert sizes["instructions"] > 0
    assert 0 < sizes["catalogue/three recall tools"] < sizes["catalogue/all inputs"]
    for step in (
        "bootstrap",
        "summary",
        "get",
        "search",
        "update",
        "history",
        "stale",
        "list1",
        "list5",
        "list50",
    ):
        response = json.loads(samples[step + "/wire"][0])["result"]
        assert response["structuredContent"] == json.loads(samples[step + "/structured"][0])
        assert response["content"][0]["text"] == samples[step + "/text"][0]
    assert sizes["recall + update"] == sum(
        sizes[step + "/request"] + sizes[step + "/text"]
        for step in ("bootstrap", "summary", "search", "update")
    )
    assert sizes["list1/text"] < sizes["list5/text"] < sizes["list50/text"]
    assert samples["page/one history lookup"][:3] == [
        *samples["page/current"],
        *samples["history/request"],
    ]
    original = json.loads(samples["list50/text"][0])["result"]["records"]
    for count in (3, 50):
        result = json.loads(samples[f"page/{count} contributors"][1])["result"]
        assert len(result["contributors"]) == count
        assert {row.pop("last_changed_by") for row in result["records"]} == set(
            result["contributors"]
        )
        assert result["records"] == original
        history = json.loads(samples["page/one history lookup"][-1])
        (update,) = (e for e in history["result"]["events"] if e["kind"] == "update")
        labels = json.loads(samples[f"page/{count} labels"][1])["result"]["records"]
        target = next(row for row in labels if row["id"] == update["id"])
        assert result["contributors"][target["last_changed_by"]] == update["changed_by"]


def test_components_are_counted_separately_and_growth_is_informational() -> None:
    assert totals({"parts": ["abc", "def"]}, lambda text: 1) == {"parts": 2}
    assert difference(125, 100) == "+25 (+25.0%)"
    assert difference(75, 100) == "-25 (-25.0%)"
    assert difference(1, 0) == "+1 (no ratio)"
