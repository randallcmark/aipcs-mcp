# Agent integration

This guide is vendor-adaptable. Translate the command and argument array into
your MCP client's local stdio configuration format.

The JSON examples use the published `aipcs` distribution name.

## MCP process

SQLite requires Python's SQLite library to be at least 3.51.3. Install the
managed runtime with `uv python install 3.14`, then configure the server entry
below. Replace the data-root placeholder with an absolute private path and keep
it and the principal stable across sessions. Add any outer server-name wrapper
your client requires; see the [quickstart](quickstart.md) for details.

```json
{
  "command": "uvx",
  "args": [
    "--python",
    "3.14",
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

PostgreSQL uses `aipcs[postgresql]`, `--profile postgresql`, and
`--postgres-dsn-env NAME`. Put the DSN itself in the process environment, not
in agent instructions or tool arguments.

## Streamable HTTP service

The service transport exposes the identical tool catalogue and envelopes as
the local process. Configure an MCP client that supports Streamable HTTP with
the single endpoint URL selected by the operator (for example,
`https://memory.example.test/mcp`); do not add per-tool URLs or embed storage
credentials in agent instructions. The endpoint must be served through the
trusted TLS/authentication gateway described in
[storage and deployment](storage.md). AIPCS's configured principal and MCP
session identifier are not client credentials.

## Recommended agent protocol

MCP initialization supplies a short orientation matched to the available tools.
Tool descriptions reinforce exact recall, schema inspection and unchanged-request
retry. This helps clients that have no workspace instruction file; clients may
display or use this metadata differently, so the copyable instruction below
remains useful. Neither route prescribes a domain or task schema.

1. At the beginning of a session, call `aipcs_bootstrap` when available to
   orient to service shapes; bootstrap does not retrieve record values.
2. Select services likely to help with the current task, then call
   `aipcs_service_summary` for a selected materialised service.
3. Recall bounded, relevant records when earlier context could inform the work.
   Follow the declared filter modes and guidance; use `aipcs_service_inspect`
   for the complete manifest and constraints when needed. Revisit relevant
   memory at a task change, significant decision, context gap or compaction.
4. Persist durable information when it becomes useful; do not wait for
   context exhaustion.
5. Before compaction or handoff, persist decisions, state, evidence, and the
   next action.
6. Retry uncertain mutations with the exact same request and idempotency key.
7. Evolve a schema only when the current model cannot represent durable
   information cleanly.
8. Treat maintenance candidates as prompts for judgment, never automatic
   deletion instructions.

The tool catalogue includes MCP effect hints: reads are read-only, every tool
operates within the configured memory service, and unchanged mutation requests
are idempotent. Updates, deletion, schema evolution and membership changes are
conservatively marked as potentially destructive because they can replace
metadata or remove state. These hints are not authorization; a new idempotency
key is a new intent, not a retry.

Choose your domain model for anticipated future questions, including useful
identity, relationships, sources and uncertainty. Let the agent's role suggest
what to notice without forcing a role-specific schema. Recall relevant memory
when it will help the task, and persist useful context as it arises within the
user's agreed scope; neither step needs to wait for compaction.

Choose domain fields that preserve useful sources, observations and uncertainty.
Server-managed `created_via` identifies creation provenance; it does not establish
the authority or truth of a remembered claim. Reconsider the model when exact
recall becomes awkward, while retaining evidence and using supported additive
evolution. Successful storage alone does not establish useful recall.

## Bootstrap and retrieval

```json
{"limit": 100}
```

Then:

```json
{
  "service_id": "11111111-2222-4333-8444-555555555555",
  "sample": 0
}
```

Use the summary's declared filter modes. This example combines exact scalar
equality with one membership value:

```json
{
  "service_id": "11111111-2222-4333-8444-555555555555",
  "entity_name": "note",
  "filters": {"status": "active", "tags": "release"},
  "limit": 50
}
```

Do not invent filters beyond the summary's declared modes.

## Persistence and replay

```json
{
  "service_id": "11111111-2222-4333-8444-555555555555",
  "entity_name": "note",
  "record": {
    "title": "Release decision",
    "status": "active",
    "tags": ["release"],
    "detail": "Ship only after the exact release gate passes."
  },
  "idempotency_key": "create-release-decision-001"
}
```

If the response is lost, replay this exact call. For an update, use the latest
returned record version:

```json
{
  "service_id": "11111111-2222-4333-8444-555555555555",
  "entity_name": "note",
  "record_id": "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
  "updates": {"status": "complete"},
  "expected_record_version": 1,
  "idempotency_key": "complete-release-decision-001"
}
```

## Schema evolution

Inspect the current complete manifest and revisions. Construct one complete
target manifest with `schema_version` advanced by exactly one, a continuous
`migration_history`, and only supported additive changes. Then call
`aipcs_service_evolve` with the exact current service and schema revisions.

Do not send SQL, a partial delta, rename/remove instructions, or a schema
inferred without inspecting the current service. See
[Manifest v2](manifest-v2.md).

## Maintenance

Call `aipcs_maintenance_scan` with bounded scan types appropriate to fields the
service actually declares. Review returned candidates, retrieve necessary
records, and decide through ordinary update/delete/branch operations. Never
describe the scan as truth ranking or garbage collection.

## Pre-compaction persistence

Before a context reset, persist only durable information:

- decisions and rationale;
- completed work and evidence;
- unresolved risks or questions;
- current revisions or stable external references when useful; and
- one explicit resume point.

Avoid dumping transcripts, hidden prompts, credentials, temporary logs, or
large working notes into memory. A compact handoff record is more useful than
an unstructured session archive.

See the copyable [AGENTS.md example](../examples/agent-instructions/AGENTS.md)
and the optional [seeded guide service](../examples/agent-instructions/seeded-guide-service.md).
