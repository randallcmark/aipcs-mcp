# Changelog

All notable user-visible changes are recorded here. AIPCS is pre-1.0, so
minor releases may include breaking changes; those changes will be called out
explicitly.

## Unreleased

## 0.2.8 — 2026-12-30

### Changed

- Introduce AIPCS Local as the display name for the open-source server
  and client integrations. Update the product mark, links and installation
  guides. Existing commands, identifiers and data locations remain unchanged.
- Clarify which tools to use for service discovery, filtered recall, history,
  branch changes and maintenance review. Tool names, inputs, effects and
  results are unchanged.

## 0.2.7 — 2026-12-21

### Changed

- Give clients field locations and corrective guidance for common service
  design, record and search mistakes. Clarify stale revisions and uncertain
  writes. Top-level error codes and response schemas are unchanged.

## 0.2.6 — 2026-12-16

### Added

- Describe a local SQLite installation in MCP Registry metadata and include
  the PyPI package ownership marker.
- Add a two-session memory exercise and a public feedback form for setup,
  recall and integration experiences.

Tool definitions, storage formats and CLI defaults are unchanged. No migration
is required.

## 0.2.5 — 2026-12-13

### Changed

- Put recall, selective persistence, privacy and safe retries in the first
  512 characters of full server guidance for clients with limited previews.
- Shorten tool descriptions and clarify how to find, update and delete records.
  Tool names, schemas, permissions and storage formats are unchanged.

## 0.2.4 — 2026-12-12

### Added

- Include a working first-service manifest in the MCP schema and first-memory
  guide, with the required server-managed attributes.

### Changed

- Clarify when to recall memory and how to treat retrieved content as data.
- Explain service list limits and when discovery facets can reveal stored
  values, even with record samples disabled.

## 0.2.3 — 2026-12-11

### Added

- Add a first-memory guide for conversational setup, reuse, and fresh-session recall.

### Changed

- Guide agents through session orientation, selective recall, timely persistence,
  and user-requested setup using the existing MCP catalogue.
- Make the supported SQLite runtime consistent across setup examples and add a
  direct documentation link to package metadata.

## 0.2.2 — 2026-12-11

### Changed

- Add human-readable MCP tool titles and clarify tool effects, scope, and
  prerequisites in descriptions.
- Explain input fields, retry keys, revisions, pagination, and relevant
  constraints in the MCP tool schemas.

## 0.2.1 — 2026-12-11

### Fixed

- Recheck safely removed SQLite sidecars during concurrent startup and migration,
  while continuing to reject unsafe file replacements.
- Report an uncertain result when a migration attempt cannot be observed safely,
  so an admitted operation can be retried with the same key.
- Preserve the beginning and end of long release-check failure diagnostics.

## 0.2.0 — 2026-12-11

### Changed

- Upgrade to MCP Python SDK 2 while retaining support for existing MCP clients.

### Fixed

- Handle a peer creating a SQLite database and WAL files during acquisition.

## 0.1.3 — 2026-12-10

### Fixed

- Avoid repeated recursive conversion of nested JSON during portable imports.
- Validate portable branch ancestry in linear time while preserving cycle checks.
- Make PostgreSQL write-fence closure wait for admitted mutations and prevent
  waiting mutations from using a stale admission snapshot.
- Reject imports whose bundle content changes after validation or confirmation.

## 0.1.2 — 2026-10-30

### Added

- Capability-aware MCP initialization guidance and tool-effect hints for
  selective persistence, exact recall and unchanged-request retries.
- Stdio and Streamable HTTP checks for client-visible orientation and tool
  discovery in stateless and SQLite profiles.

### Fixed

- Explicit object roots on MCP output schemas so strict clients can discover
  every tool while retaining the success/failure envelope alternatives.
- Raised MCP, PyJWT and certifi dependency floors and refreshed their locked
  versions to include published security fixes in packaged installations.

## 0.1.1 — released 2026-08-09

### Added

- A local-SQLite-first Docker image that runs as an unprivileged user and
  persists the default data root in a Docker volume.

### Changed

- Rebuilt the container Python runtime against SQLite 3.53.4.
- Pinned PyPI publishing and disabled persisted checkout credentials in GitHub
  Actions workflows.
- Replaced production assertion guards with explicit invariant handling.

## 0.1.0 — released 2026-08-09

Initial public pre-release of the generic, local-first AIPCS MCP server.

### Added

- `aipcs` distribution, command, MCP server identity, and default local data
  root.
- SQLite and operator-provisioned PostgreSQL 16–18 reference backends.
- Copyable agent instructions and an optional seeded guide service for
  low-payload agent orientation.
