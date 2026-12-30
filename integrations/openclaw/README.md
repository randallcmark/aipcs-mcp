# AIPCS Local for OpenClaw

[<img src="https://www.indigo-blocks.uk/assets/aipcs-mark.svg" alt="AIPCS" width="80" height="80">](https://www.indigo-blocks.uk/aipcs/local/)

Give your OpenClaw agent a place to keep project decisions and their
rationale. In a later session it can look up the current decision, inspect
the history and adapt the record structure as your work changes.

AIPCS Local is an MCP companion. OpenClaw keeps its memory slot and
`MEMORY.md`. The companion needs no hosted account or embedding model
and does not capture conversations automatically.

## Requirements

- OpenClaw 2026.12.14 or a compatible newer release, with its supported Node runtime.
- Linux or macOS. Install [uv](https://docs.astral.sh/uv/) and make `uvx` available on the **gateway process's** PATH. When OpenClaw runs in a container, install it in that environment, not just on the host.
- A local POSIX filesystem and SQLite 3.51.3 or newer in the Python runtime. The first launch may need network access to fetch Python 3.14 and the pinned `aipcs@0.2.8` distribution and dependencies. OpenClaw and uv may keep their normal caches; memory records are stored separately.

## Install and try

Install `@randallcmark/aipcs-openclaw` from ClawHub.

```sh
openclaw plugins install clawhub:@randallcmark/aipcs-openclaw
```

Review the MCP capability requested by OpenClaw. Reload or restart the gateway if required by your install, then open a fresh session. Ask for an AIPCS server-info check and a **synthetic** first memory. See [Your first useful memory](https://github.com/randallcmark/aipcs-mcp/blob/main/docs/first-memory.md) for the save and recall flow. The server name is `aipcs-structured`; use `openclaw plugins inspect aipcs-openclaw` to see its declaration. `openclaw mcp list` only lists MCP entries explicitly configured in `openclaw.json`, not this manifest declaration. If it is missing from the session, check your agent's tool policy and whether the plugin is enabled.

## Storage and access

A normal managed install is copied into the profile's `extensions/aipcs-openclaw` directory. AIPCS creates the separate `aipcs-openclaw` store under that OpenClaw state directory with mode 0700. Different OpenClaw state directories produce different stores; agents or sessions sharing the same profile use the same store. Do not enable this server for other users or agents unless they should be able to read **and mutate** all records in that profile. Some tools can delete records; OpenClaw's tool policy remains authoritative. Tool results can become part of your configured model's context.

Linked and other nonstandard install layouts require an explicit absolute SQLite data root: override the full `mcp.servers.aipcs-structured` definition with stdio, command `node`, and args `["/absolute/path/to/launch.mjs", "/absolute/profile-specific/data-root"]`. It does not silently fall back to the user's generic AIPCS directory. Use the AIPCS project's [backup and migration instructions](https://github.com/randallcmark/aipcs-mcp/blob/main/docs/backup-and-migration.md) for logical exports; don't copy only the SQLite main file while it is open.

No network listener, provider credentials, telemetry, or background daemon is added. Disable the plugin to stop offering its tools. Back up or retire stored records separately rather than assuming removal deletes them.
