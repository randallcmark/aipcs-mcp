# Troubleshooting

Start with JSON output:

```text
aipcs config validate [configuration options]
aipcs status [configuration options]
aipcs doctor [configuration options]
aipcs storage status [configuration options]
```

These commands are bounded and redacted. Do not add database credentials,
storage paths, or private record content to public issue reports.

## SQLite profile reports `sqlite_runtime_unsupported`

SQLite persistence requires SQLite 3.51.3 or newer because older runtimes are
affected by SQLite's WAL-reset data-integrity defect. AIPCS reports the detected
SQLite version in the safe error envelope and in `aipcs config show`; no paths,
records, or configuration values are disclosed.

Installing or upgrading a system `sqlite3` command normally does not change the
SQLite library used by Python. Use a managed Python runtime instead:

```text
uv python install 3.14
uv run --python 3.14 aipcs config validate --profile sqlite --principal-id my-agent
```

For an installed command, use the same selection with `uvx --python 3.14`.
Alternatively, select the PostgreSQL profile with the `[postgresql]` extra; it
is not affected by this SQLite runtime requirement. Do not patch out the
runtime check or set an assumed-safe override.

## The profile validates but the server does not start

`config validate` checks structure only. It does not read the PostgreSQL DSN,
load an optional driver, open a path, connect to a database, or inspect
migrations. `serve` performs those live checks and may fail later.

For SQLite, verify the supported platform, local filesystem, private ownership
and modes, SQLite version, and parent accessibility. For PostgreSQL, verify the
`[postgresql]` extra, referenced environment variable, connectivity, dedicated
role permissions, and supported major version.

## Read-only commands report uninitialised or migration required

That is intentional: inspection never mutates storage. Start the configured
`aipcs serve` process to perform the supported registry migration. A supported
service-store predecessor migrates only when an admitted mutation needs it.
There is no general repair command.

## `storage_busy` or `operation_uncertain`

Check the JSON `retryable` field. When true, retry the exact request with the
same idempotency key or operation UUID, revision, and content. Do not change an
input or generate a new identifier while the original outcome is unknown.

SQLite serialises writers and uses one bounded busy timeout. Persistent
contention may mean another cooperating process has a long write transaction.

## Recovering from an MCP tool error

Check MCP `isError` and the AIPCS result's `ok` flag before using a result in
another call. A script can finish successfully even when a tool reports an
error. For example, wait for a successful design before materialising a service.

Read `structuredContent.error` or the same JSON in the text response. Use
`error.code` for control flow. For `validation_failed`, check `error.issues`
when present. Each issue has a code, a dot-separated path with zero-based
array positions, a message and an optional correction. Clients should accept
unfamiliar issue codes and an empty issue list. Wording can change.

| Example issue or error | What to do next |
| --- | --- |
| `membership_requires_string_list` at `schema.entities.0.attributes.6.retrieval_mode` | For exact lookup on the seventh attribute of the first entity, omit `retrieval_mode`. For searchable tags, use `string_list` with `membership`. |
| `string_list_not_indexable` | Remove the index targeting the list. Search by passing one string as the filter value. |
| `managed_field` | Keep the managed declaration in the design. Remove its value from the record write. |
| `validation_failed` with no issues | Follow the message. Check required fields and types with `aipcs_service_inspect` or available filters with `aipcs_service_summary`. |

`retryable` applies to repeating an unchanged request. A validation failure
needs a correction. Use a fresh idempotency key for a changed mutation.
If the outcome of a write is uncertain, replay the exact request with its
original key. Never continue a sequence using missing revisions.

## `stale_revision`

Another successful mutation advanced the object. Inspect it again, decide
whether the intended action still applies, then issue a new operation with the
new exact revision and a new idempotency key or operation UUID.

## `changed_fingerprint`

The same idempotency key or operation UUID was reused with different content.
Recover the original request and replay it exactly, or use a new identifier
for a genuinely new action.

## Import is rejected

Use a regular, non-symlink file. Confirm it is a complete AIPCS export, has not
been modified, is within documented limits, and targets a registry where the
service identity is available. Run `import --dry-run` before an actual import.

## SQLite database files appear incomplete when copied

Do not copy only the main database while WAL is active. Retain the complete
data root and use the logical export workflow for supported cross-installation
transfer. A physical online-backup procedure is not currently supplied.

## Safe diagnostics

Public errors are intentionally terse. Preserve:

- package version;
- MCP contract version from `aipcs_server_info`;
- operating system and SQLite or PostgreSQL major version;
- command name, safe JSON error code, and retryable flag; and
- whether the problem reproduces with synthetic data.

Do not publish config files, environment values, paths, DSNs, logs containing
record prose, export artifacts, databases, transcripts, or personal agent
instructions.
