"""PostgreSQL logical transfer parity and write-admission proof."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import replace
from datetime import UTC, datetime
from threading import Event
from time import monotonic, sleep
from uuid import UUID

import pytest
from fixtures import entity

from aipcs_mcp.application.models import MaterialisationStorage, Service
from aipcs_mcp.application.portable_store import (
    BranchMembership,
    PortableStoreMember,
    WriteAdmissionFence,
)
from aipcs_mcp.manifest_v2 import ManifestV2
from aipcs_mcp.records import (
    BranchValue,
    CreateRecordCommand,
    DataFailure,
    FrozenJsonObject,
    RecordHistoryEvent,
    RecordValue,
    compile_record_specification,
)
from aipcs_mcp.storage.postgresql import data_store as data_module
from aipcs_mcp.storage.postgresql import portable as portable_module
from aipcs_mcp.storage.postgresql.connection import PostgreSQLDsn, connect_postgresql
from aipcs_mcp.storage.postgresql.data_store import PostgreSQLMaterialisedDataStore
from aipcs_mcp.storage.postgresql.portable import PostgreSQLPortableServiceStore

from .container import PostgresTestTarget

AT = datetime(2026, 7, 24, 12, tzinfo=UTC)
SERVICE_ID = UUID("40000000-0000-4000-8000-000000000001")
RECORD_ID = UUID("50000000-0000-4000-8000-000000000001")
BRANCH_ID = UUID("60000000-0000-4000-8000-000000000001")
PRINCIPAL = "portable-postgresql"


@pytest.mark.parametrize("repeatable_read", [False, True])
def test_write_waiting_for_closure_observes_closed_fence(postgres_test_target, repeatable_read):
    dsn = PostgreSQLDsn(postgres_test_target.dsn)
    adapter = PostgreSQLPortableServiceStore(dsn, clock=lambda: AT)
    service_id = UUID(int=200 + repeatable_read, version=4)
    service = replace(_service(), service_id=service_id,
                      storage=MaterialisationStorage("postgresql", f"svc_{service_id.hex}"))
    closed = WriteAdmissionFence(1, "closed")
    assert adapter.stage(service, _members(), closed).status == "staged"
    opened = adapter.transition_fence(service, closed, "open").fence
    locator = adapter._catalog.allocate(service_id)

    def factory(dsn, policy):
        connection = connect_postgresql(dsn, policy)
        if repeatable_read:
            connection.execute("SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            connection.commit()
        return connection

    store = PostgreSQLMaterialisedDataStore(dsn, connection_factory=factory, clock=lambda: AT)
    holder = adapter._connect(locator.namespace)
    observer = adapter._connect(locator.namespace)
    observer.autocommit = True
    try:
        holder.execute("BEGIN")
        portable_module._acquire_advisory_lock(holder, locator.namespace)
        portable_module._write_fence(holder, locator.namespace, PRINCIPAL,
                                     WriteAdmissionFence(opened.generation + 1, "closed"), AT)
        with ThreadPoolExecutor(max_workers=1) as workers:
            mutation = workers.submit(
                store.create_record, locator, PRINCIPAL, "test", compile_record_specification(_manifest()),
                CreateRecordCommand("note", FrozenJsonObject.from_mapping({"body": "late"}), "late-write"),
            )
            try:
                deadline = monotonic() + 4
                waiting = False
                while monotonic() < deadline and not mutation.done():
                    waiting = observer.execute(
                        "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_locks "
                        "WHERE locktype='advisory' AND NOT granted)"
                    ).fetchone()[0]
                    if waiting:
                        break
                    sleep(0.01)
                assert waiting, "mutation did not wait for the lifecycle transaction"
            finally:
                holder.commit()
            assert mutation.result(timeout=5) == DataFailure("write_admission_closed")
    finally:
        holder.close()
        observer.close()


@pytest.mark.parametrize("absent_fence", [False, True])
def test_fence_closure_drains_admitted_writes(postgres_test_target, monkeypatch, absent_fence):
    dsn = PostgreSQLDsn(postgres_test_target.dsn)
    adapter = PostgreSQLPortableServiceStore(dsn, clock=lambda: AT)
    service_id = UUID(int=100 + absent_fence, version=4)
    service = replace(_service(), service_id=service_id,
                      storage=MaterialisationStorage("postgresql", f"svc_{service_id.hex}"))
    closed = WriteAdmissionFence(1, "closed")
    assert adapter.stage(service, _members(), closed).status == "staged"
    opened = adapter.transition_fence(service, closed, "open").fence
    locator = adapter._catalog.allocate(service_id)
    if absent_fence:
        from aipcs_mcp.storage.postgresql.data_core import qualified
        from aipcs_mcp.storage.postgresql.service_store_migrations import MUTATION
        from aipcs_mcp.storage.write_admission import FENCE_OPERATION_KIND, INITIAL_FENCE

        connection = adapter._connect(locator.namespace)
        try:
            connection.execute(
                f"DELETE FROM {qualified(locator.namespace, MUTATION)} WHERE operation_kind=%s",
                (FENCE_OPERATION_KIND,),
            )
            connection.commit()
        finally:
            connection.close()
        opened = INITIAL_FENCE

    admitted, release, closing = Event(), Event(), Event()
    original_lock = data_module._lock_idempotency
    original_close_lock = portable_module._acquire_advisory_lock

    def pause_write(connection, namespace, principal, key):
        original_lock(connection, namespace, principal, key)
        if key == "paused-write":
            admitted.set()
            assert release.wait(5)

    def observe_close(connection, namespace):
        closing.set()
        return original_close_lock(connection, namespace)

    monkeypatch.setattr(data_module, "_lock_idempotency", pause_write)
    monkeypatch.setattr(portable_module, "_acquire_advisory_lock", observe_close)
    store = PostgreSQLMaterialisedDataStore(dsn, clock=lambda: AT)
    specification = compile_record_specification(_manifest())

    def write(key):
        return store.create_record(locator, PRINCIPAL, "test", specification,
                                   CreateRecordCommand("note", FrozenJsonObject.from_mapping({"body": key}), key))

    with ThreadPoolExecutor(max_workers=2) as workers:
        mutation = workers.submit(write, "paused-write")
        try:
            assert admitted.wait(5)
            # Independent writes must still proceed while another write is active.
            assert not isinstance(workers.submit(write, "parallel-write").result(timeout=5), DataFailure)
            transition = workers.submit(adapter.transition_fence, service, opened, "closed")
            assert closing.wait(5)
            with pytest.raises(TimeoutError):
                transition.result(timeout=0.25)
        finally:
            release.set()
        assert not isinstance(mutation.result(timeout=5), DataFailure)
        assert transition.result(timeout=5).status == "applied"
    assert write("after-close") == DataFailure("write_admission_closed")


def _manifest() -> ManifestV2:
    return ManifestV2.model_validate(
        {
            "manifest_version": 2,
            "schema_version": 1,
            "entities": [
                entity(
                    "note",
                    [{"name": "body", "type": "string", "required": True}],
                )
            ],
            "relationships": [],
            "indices": [],
            "query_patterns": [],
            "discovery_facets": [],
            "migration_history": [],
        }
    )


def _service() -> Service:
    manifest = _manifest()
    return Service(
        SERVICE_ID,
        PRINCIPAL,
        "notes",
        "project",
        "portable notes",
        AT,
        AT,
        AT,
        manifest,
        1,
        "materialised",
        "suspended",
        3,
        AT,
        MaterialisationStorage("postgresql", f"svc_{SERVICE_ID.hex}"),
    )


def _members() -> tuple[PortableStoreMember, ...]:
    fields = FrozenJsonObject.from_mapping({"body": "remember"})
    return (
        PortableStoreMember(
            "record", RecordValue("note", RECORD_ID, 1, AT, AT, "import", fields)
        ),
        PortableStoreMember(
            "history",
            RecordHistoryEvent("note", RECORD_ID, 1, "create", AT, None, fields),
        ),
        PortableStoreMember(
            "branch",
            BranchValue(
                BRANCH_ID,
                "main",
                "Main",
                "Primary memory",
                None,
                None,
                "active",
                None,
                AT,
                AT,
                1,
            ),
        ),
        PortableStoreMember(
            "branch_membership",
            BranchMembership(BRANCH_ID, "note", RECORD_ID, "primary"),
        ),
    )


def test_postgresql_matches_sqlite_portable_fixture_and_fence(
    postgres_test_target: PostgresTestTarget,
    monkeypatch,
) -> None:
    dsn = PostgreSQLDsn(postgres_test_target.dsn)
    adapter = PostgreSQLPortableServiceStore(dsn, clock=lambda: AT)
    closed = WriteAdmissionFence(1, "closed")
    assert adapter.stage(_service(), _members(), closed).status == "staged"
    with adapter.open_snapshot(_service(), closed) as reader:
        assert reader.fence == closed
        assert tuple(reader) == _members()
    assert adapter.observe(_service(), closed, _members())
    assert adapter.stage(_service(), _members(), closed).status == "already_staged"

    store = PostgreSQLMaterialisedDataStore(dsn, clock=lambda: AT)
    specification = compile_record_specification(_manifest())
    locator = adapter._catalog.allocate(SERVICE_ID)
    command = CreateRecordCommand(
        "note", FrozenJsonObject.from_mapping({"body": "blocked"}), "blocked"
    )
    assert store.create_record(locator, PRINCIPAL, "test", specification, command) == DataFailure(
        "write_admission_closed"
    )
    opened = adapter.transition_fence(_service(), closed, "open")
    assert opened.fence == WriteAdmissionFence(2, "open")
    assert not isinstance(
        store.create_record(locator, PRINCIPAL, "test", specification, command), DataFailure
    )

    fault_service_id = UUID("40000000-0000-4000-8000-000000000002")
    fault_service = replace(
        _service(),
        service_id=fault_service_id,
        storage=MaterialisationStorage(
            "postgresql", f"svc_{fault_service_id.hex}"
        ),
    )
    original = portable_module._write_fence
    monkeypatch.setattr(
        portable_module,
        "_write_fence",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("fault")),
    )
    try:
        try:
            adapter.stage(fault_service, _members(), closed)
        except RuntimeError as error:
            assert str(error) == "fault"
        else:
            raise AssertionError("fault was not injected")
    finally:
        monkeypatch.setattr(portable_module, "_write_fence", original)
    assert adapter.stage(fault_service, _members(), closed).status == "staged"
    assert adapter.observe(fault_service, closed, _members())
    archived = replace(fault_service, operational_status="archived")
    assert adapter.purge(archived).status == "purged"
    assert adapter.is_absent(archived)
    assert adapter.purge(archived).status == "already_absent"
