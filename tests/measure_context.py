"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: local stdio review workload."""

import argparse
import json
import tempfile
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import anyio
from fixtures import valid_manifest
from stdio_helpers import (
    RawProcess,
    close_process,
    raw_initialize,
    read_response_line,
    send_line,
    spawn_raw,
    sqlite_parameters,
    successful,
)

Samples = dict[str, list[str]]
RECALL = {"aipcs_bootstrap", "aipcs_service_summary", "aipcs_record_search"}


def compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def catalogue(samples: Samples, tools: list[dict[str, Any]]) -> None:
    for key in ("description", "inputSchema", "outputSchema"):
        samples[f"catalogue/{key}"] = [compact([tool[key] for tool in tools])]
    inputs = [{key: tool[key] for key in ("name", "description", "inputSchema")} for tool in tools]
    selected = [tool for tool in inputs if tool["name"] in RECALL]
    assert len(selected) == len(RECALL)
    samples["catalogue/three recall tools"] = [compact(selected)]
    samples["catalogue/all inputs"] = [compact(inputs)]


async def collect(raw: RawProcess) -> Samples:
    """Measure real responses, keeping setup and alternative paths out of the journey."""
    samples = {"instructions": [(await raw_initialize(raw))["instructions"]]}
    sequence = 1

    async def request(method: str, params: dict[str, Any]) -> str:
        nonlocal sequence
        sequence += 1
        await send_line(raw, dict(jsonrpc="2.0", id=sequence, method=method, params=params))
        return (await read_response_line(raw, sequence)).decode()

    listing = await request("tools/list", {})
    samples["catalogue/wire"] = [listing]
    catalogue(samples, json.loads(listing)["result"]["tools"])

    async def call(name: str, label: str = "", **arguments: Any) -> dict[str, Any]:
        params = {"name": "aipcs_" + name, "arguments": arguments}
        line = await request("tools/call", params)
        reply = json.loads(line)["result"]
        text = reply["content"][0]["text"]
        envelope = reply["structuredContent"]
        assert len(reply["content"]) == 1 and json.loads(text) == envelope
        if label:
            samples[label + "/wire"] = [line]
            samples[label + "/structured"] = [compact(envelope)]
            samples[label + "/text"] = [text]
            samples[label + "/request"] = [compact(params)]
        if label == "stale":
            assert reply["isError"] and envelope["error"]["code"] == "stale_record_version"
            return envelope
        assert not reply.get("isError")
        return successful(envelope)

    seed = await call(
        "service_seed",
        domain_name="projects",
        domain_class="project_memory",
        intent_description="Track synthetic project milestones.",
        idempotency_key="seed-review",
    )
    service = {"service_id": seed["service_id"]}
    design = await call(
        "service_design", **service, schema=valid_manifest(), idempotency_key="design-review"
    )
    await call(
        "service_materialise",
        **service,
        expected_service_revision=design["service_revision"],
        expected_schema_version=design["schema_version"],
        idempotency_key="materialise-review",
    )
    scope = dict(**service, entity_name="project")
    for index in range(50):
        await call(
            "record_create",
            **scope,
            record={"title": f"Plan release {index:02}"},
            idempotency_key=f"create-review-{index}",
        )

    await call("bootstrap", "bootstrap")
    await call("service_summary", "summary", **service)
    match = await call(
        "record_search", "search", **scope, filters={"title": "Plan release 07"}, limit=5
    )
    (record,) = match["records"]
    address = dict(**scope, record_id=record["id"])
    fetched = await call("record_get", "get", **address)
    assert fetched == record
    change = dict(
        **address,
        updates={"title": "Verify release 07"},
        expected_record_version=record["record_version"],
    )
    updated = await call("record_update", "update", **change, idempotency_key="edit-review")
    assert updated["record"]["fields"] == change["updates"]
    await call("record_update", "stale", **change, idempotency_key="stale-review")
    history = await call("record_history", "history", **address, limit=2)
    assert len(history["events"]) == 2
    for limit in (1, 5, 50):
        page = await call("record_list", f"list{limit}", **scope, limit=limit)
        assert len(page["records"]) == limit

    samples["recall + update"] = [
        samples[f"{step}/{part}"][0]
        for step in ("bootstrap", "summary", "search", "update")
        for part in ("request", "text")
    ]
    compare_contributors(samples, record["id"])
    return samples


def compare_contributors(samples: Samples, target: str) -> None:
    """Simulate alternative projections on copies. No identity fields go to the server."""
    page = json.loads(samples["list50/text"][0])
    history = json.loads(samples["history/text"][0])
    request = samples["list50/request"]
    samples["page/current"] = request + samples["list50/text"]
    rows = page["result"]["records"]
    position = next(i for i, row in enumerate(rows) if row["id"] == target)
    for count in (3, 50):
        actors = {
            f"a{i}": str(uuid5(NAMESPACE_URL, f"https://example.org/{i}")) for i in range(count)
        }
        annotated = deepcopy(page)
        for i, row in enumerate(annotated["result"]["records"]):
            row["last_changed_by"] = f"a{(i - position) % count}"
        samples[f"page/{count} labels"] = [*request, compact(annotated)]
        annotated["result"]["contributors"] = actors
        samples[f"page/{count} contributors"] = [*request, compact(annotated)]

    (update,) = (event for event in history["result"]["events"] if event["kind"] == "update")
    update["changed_by"] = str(uuid5(NAMESPACE_URL, "https://example.org/0"))
    samples["page/one history lookup"] = [
        *samples["page/current"],
        *samples["history/request"],
        compact(history),
    ]


async def measure() -> Samples:
    with tempfile.TemporaryDirectory() as temp:
        raw = await spawn_raw(sqlite_parameters(Path(temp).resolve() / "data", "review-principal"))
        try:
            return await collect(raw)
        finally:
            await close_process(raw)


def totals(samples: Samples, count: Callable[[str], int]) -> dict[str, int]:
    return {key: sum(map(count, parts)) for key, parts in samples.items()}


def difference(value: int, base: int) -> str:
    delta = value - base
    return f"{delta:+d} ({delta / base:+.1%})" if base else f"{delta:+d} (no ratio)"


def main() -> None:
    parser = argparse.ArgumentParser(description="Review synthetic MCP context costs.")
    parser.add_argument("--tokens", choices=("o200k_base", "cl100k_base"))
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--compare", type=Path, help="Compare against a previous --json report")
    output.add_argument("--json", action="store_true", help="Emit counts only")
    args = parser.parse_args()
    samples = anyio.run(measure)
    metrics = {"UTF-8 bytes": totals(samples, lambda text: len(text.encode()))}
    if args.tokens:
        try:
            import tiktoken
        except ImportError:
            parser.error("Token counts require tiktoken. See docs/context-review.md.")

        encoding = tiktoken.get_encoding(args.tokens)
        metrics[f"{args.tokens} tokens (tiktoken {tiktoken.__version__})"] = totals(
            samples, lambda text: len(encoding.encode_ordinary(text))
        )
    if args.json:
        print(json.dumps(metrics, indent=2))
        return

    previous = json.loads(args.compare.read_text()) if args.compare else {}
    if args.compare and metrics.keys() != previous.keys():
        parser.error("Use the same units, encoding and tokenizer version as the comparison report")
    for unit, values in metrics.items():
        print(f"\n{unit}   (alternative representations, do not sum rows)")
        for label, value in values.items():
            change = ""
            if args.compare:
                old = previous[unit].get(label)
                change = "new" if old is None else difference(value, old)
            if label.startswith("page/") and label != "page/current":
                change += "  vs current page " + difference(value, values["page/current"])
            print(f"{label:34} {value:8}  {change}".rstrip())
        for removed in previous.get(unit, {}).keys() - values.keys():
            print(f"{removed:34}  removed")


if __name__ == "__main__":
    main()
