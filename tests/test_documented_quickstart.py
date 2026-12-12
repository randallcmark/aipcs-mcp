"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: public quickstart contract."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import anyio
import pytest
from stdio_helpers import async_session, call_envelope, sqlite_parameters, successful

ROOT = Path(__file__).resolve().parents[1]
JSON_FENCE = re.compile(r"```json\n(.*?)\n```", re.DOTALL)
pytestmark = pytest.mark.requires_sqlite


def documented_payload(required_keys: set[str]) -> dict[str, object]:
    blocks = [
        json.loads(block) for block in JSON_FENCE.findall((ROOT / "docs/quickstart.md").read_text())
    ]
    return next(block for block in blocks if set(block) == required_keys)


def test_documented_quickstart_persists_a_record_across_restart(tmp_path: Path) -> None:
    root = tmp_path / "documented-quickstart"
    os.chmod(root.parent, 0o700)
    seed = documented_payload(
        {"domain_name", "domain_class", "intent_description", "idempotency_key"}
    )
    design = documented_payload({"service_id", "idempotency_key", "schema"})
    materialise = documented_payload(
        {
            "service_id",
            "expected_service_revision",
            "expected_schema_version",
            "idempotency_key",
        }
    )
    create = documented_payload({"service_id", "entity_name", "record", "idempotency_key"})
    listed = documented_payload({"service_id", "entity_name", "limit"})
    search = documented_payload({"service_id", "entity_name", "filters", "limit"})

    async def exercise() -> None:
        async with async_session(sqlite_parameters(root, "quickstart-principal")) as session:
            seeded_envelope, failed = await call_envelope(session, "aipcs_service_seed", seed)
            assert failed is False
            service_id = successful(seeded_envelope)["service_id"]

            design["service_id"] = service_id
            designed_envelope, failed = await call_envelope(session, "aipcs_service_design", design)
            assert failed is False
            designed = successful(designed_envelope)

            materialise["service_id"] = service_id
            materialise["expected_service_revision"] = designed["service_revision"]
            materialise["expected_schema_version"] = designed["schema_version"]
            materialised_envelope, failed = await call_envelope(
                session, "aipcs_service_materialise", materialise
            )
            assert failed is False
            assert successful(materialised_envelope)["design_state"] == "materialised"

            create["service_id"] = service_id
            created_envelope, failed = await call_envelope(session, "aipcs_record_create", create)
            assert failed is False
            created = successful(created_envelope)["record"]

        async with async_session(sqlite_parameters(root, "quickstart-principal")) as session:
            # A fresh client discovers the existing service before deciding to reuse it.
            oriented, failed = await call_envelope(session, "aipcs_bootstrap", {})
            assert failed is False
            assert any(
                item["service_id"] == service_id for item in successful(oriented)["services"]
            )
            summary, failed = await call_envelope(
                session, "aipcs_service_summary", {"service_id": service_id}
            )
            assert failed is False
            assert successful(summary) is not None
            recalled, failed = await call_envelope(
                session,
                "aipcs_record_search",
                {**search, "service_id": service_id},
            )
            assert failed is False
            assert successful(recalled)["records"] == [created]
            # Replaying the original request after an uncertain response must not duplicate it.
            replayed, failed = await call_envelope(session, "aipcs_record_create", create)
            assert failed is False
            assert successful(replayed)["replayed"] is True
            assert successful(replayed)["record"] == created
            listed["service_id"] = service_id
            list_envelope, failed = await call_envelope(session, "aipcs_record_list", listed)
            assert failed is False
            records = successful(list_envelope)["records"]
            assert records == [created]

    anyio.run(exercise)


def test_design_example_works_without_a_prior_manifest(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    os.chmod(root.parent, 0o700)
    parameters = sqlite_parameters(root, "synthetic-principal")

    async def exercise() -> None:
        async with async_session(parameters) as session:
            tools = {item.name: item for item in (await session.list_tools()).tools}
            schema = tools["aipcs_service_design"].input_schema["properties"]["schema"]
            (example,) = schema["examples"]
            seed, failed = await call_envelope(
                session,
                "aipcs_service_seed",
                {
                    "domain_name": "decisions",
                    "domain_class": "project",
                    "intent_description": "Recall decisions by project.",
                    "idempotency_key": "seed",
                },
            )
            assert not failed
            sid = successful(seed)["service_id"]
            design, failed = await call_envelope(
                session,
                "aipcs_service_design",
                {
                    "service_id": sid,
                    "schema": example,
                    "idempotency_key": "design",
                },
            )
            assert not failed
            result = successful(design)
            _, failed = await call_envelope(
                session,
                "aipcs_service_materialise",
                {
                    "service_id": sid,
                    "expected_service_revision": result["service_revision"],
                    "expected_schema_version": result["schema_version"],
                    "idempotency_key": "materialise",
                },
            )
            assert not failed
            scope = {"service_id": sid, "entity_name": "decision"}
            fields = {"project": "harbour", "rationale": "support capacity", "tags": ["pilot"]}
            created, failed = await call_envelope(
                session,
                "aipcs_record_create",
                {
                    **scope,
                    "record": fields,
                    "idempotency_key": "create",
                },
            )
            assert not failed
            record = successful(created)["record"]

        async with async_session(parameters) as session:
            for filters in ({"project": "harbour"}, {"tags": "pilot"}):
                found, failed = await call_envelope(
                    session, "aipcs_record_search", {**scope, "filters": filters}
                )
                assert not failed
                assert successful(found)["records"] == [record]
            _, failed = await call_envelope(
                session,
                "aipcs_record_search",
                {
                    **scope,
                    "filters": {"rationale": "support capacity"},
                },
            )
            assert failed

    anyio.run(exercise)
