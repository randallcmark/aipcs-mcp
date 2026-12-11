# Quickstart

This walkthrough starts a local SQLite-backed AIPCS MCP server and reaches a
first persisted memory without cloning the repository. The example is a small
protocol exercise, not a prescribed memory model: agents can choose and evolve
structures that suit their work. For a purpose-led setup, start with the
[first-memory guide](first-memory.md).

## Requirements

- Python 3.12 or newer;
- [`uv` with `uvx`](https://docs.astral.sh/uv/getting-started/installation/);
- Linux or macOS; and
- an MCP client that can launch a local stdio server.

The SQLite profile additionally requires a Python runtime bundling SQLite
3.51.3 or newer. This protects persistent data from SQLite's WAL-reset
data-integrity defect. Install the project's supported local runtime before
using the SQLite walkthrough:

```text
uv python install 3.14
```

Use `--python 3.14` with `uvx` below when your default Python does not meet
that SQLite requirement. PostgreSQL does not have this SQLite-specific
constraint.

The `aipcs` package is published on PyPI. Use the distribution name shown in
the examples, retaining the `postgresql` extra where required.

## Configure the MCP process

Choose one stable principal and one private local data root. Reuse both on
every launch that should see the same memory. Replace the example absolute
path with your own; it is not created at that literal placeholder location.
Add this server entry using your client's MCP configuration format; clients may
require an enclosing server name or other client-specific settings.

```json
{
  "command": "uvx",
  "args": ["--python", "3.14",
    "--from",
    "aipcs",
    "aipcs",
    "serve",
    "--profile",
    "sqlite",
    "--principal-id",
    "my-agent",
    "--sqlite-data-root",
    "/absolute/private/path/aipcs-data"
  ]
}
```

The data-root parent must be operator-owned and private. AIPCS creates and
checks the data root when `serve` starts; it never searches the working
directory for configuration or data. See [storage](storage.md) before choosing
a shared or unusual location.

After the client starts the process, call `aipcs_server_info`. A ready
persistent server reports the public contract and enabled lifecycle, record,
and discovery features.

## Seed and design a memory service

Call `aipcs_service_seed`:

```json
{
  "domain_name": "project_memory",
  "domain_class": "project",
  "intent_description": "Keep durable project decisions, tasks, and context.",
  "idempotency_key": "seed-project-memory-v1"
}
```

The example keys in this walkthrough are placeholders: use a globally unique
key for each intended mutation. If an outcome is uncertain, retry the exact
request with the same key. Inspect existing services before repeating setup.

Keep the returned `service_id`. Then call `aipcs_service_design` with that ID
and this minimal manifest:

```json
{
  "service_id": "REPLACE_WITH_SERVICE_ID",
  "idempotency_key": "design-project-memory-v1",
  "schema": {
    "manifest_version": 2,
    "schema_version": 1,
    "entities": [
      {
        "name": "note",
        "attributes": [
          {"name": "id", "type": "uuid", "required": true, "primary_key": true},
          {"name": "owner_id", "type": "string", "required": true},
          {"name": "created_at", "type": "datetime", "required": true},
          {"name": "updated_at", "type": "datetime", "required": true},
          {"name": "created_via", "type": "string", "required": true},
          {"name": "record_version", "type": "integer", "required": true},
          {"name": "title", "type": "string", "required": true},
          {"name": "status", "type": "string", "required": true},
          {
            "name": "tags",
            "type": "string_list",
            "retrieval_mode": "membership"
          },
          {"name": "detail", "type": "string", "retrieval_mode": "annotation"}
        ]
      }
    ],
    "relationships": [],
    "indices": [
      {"name": "note_status_idx", "entity": "note", "fields": ["status"]}
    ],
    "query_patterns": ["Find notes by exact status or tag membership."],
    "discovery_facets": [{"entity": "note", "field": "status"}],
    "retrieval_guidance": "Search exact status or one tag before broad listing.",
    "migration_history": []
  }
}
```

Design validates and stores the schema but does not create domain tables.

## Materialise and persist the first record

The design response contains the current `service_revision` and
`schema_version`. For a newly seeded and designed service they are normally 2
and 1. Use the exact returned values with `aipcs_service_materialise`:

```json
{
  "service_id": "REPLACE_WITH_SERVICE_ID",
  "expected_service_revision": 2,
  "expected_schema_version": 1,
  "idempotency_key": "materialise-project-memory-v1"
}
```

Now call `aipcs_record_create`:

```json
{
  "service_id": "REPLACE_WITH_SERVICE_ID",
  "entity_name": "note",
  "record": {
    "title": "First durable memory",
    "status": "active",
    "tags": ["quickstart"],
    "detail": "AIPCS is connected and persistence is working."
  },
  "idempotency_key": "create-first-note"
}
```

Restart the MCP process with the same principal and data root, then call
`aipcs_record_list`:

```json
{
  "service_id": "REPLACE_WITH_SERVICE_ID",
  "entity_name": "note",
  "limit": 50
}
```

The record should still be present. To demonstrate declared membership recall,
call `aipcs_record_search` with one tag value:

```json
{
  "service_id": "REPLACE_WITH_SERVICE_ID",
  "entity_name": "note",
  "filters": {"tags": "quickstart"},
  "limit": 50
}
```

The same record should be returned. If a mutation response is lost, retry the
exact same request with the same idempotency key; do not invent a new key until
you know the original request did not commit.

## Next steps

- Learn the [service and record lifecycle](concepts.md).
- Put reusable guidance in your [agent instructions](agent-integration.md).
- Run read-only checks with the [administration CLI](administration.md).
- Plan transfer and recovery using [export and import](backup-and-migration.md).
