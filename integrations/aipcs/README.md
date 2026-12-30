# AIPCS Local

Give an agent a place to keep decisions, their rationale and what changed.
It can look up relevant context in a later session, even from another client
using the same local store.

## Install

In Claude Code run `/plugin install aipcs --marketplace randallcmark/aipcs-mcp`.
In Codex run `codex plugin marketplace add randallcmark/aipcs-mcp` followed
by `codex plugin add aipcs@indigo-blocks`. Start a new session after installation.

## Before you connect

Install [uv](https://docs.astral.sh/uv/) on macOS or Linux. Make sure the
client can find `uvx`. The first launch can download Python 3.14, the pinned
AIPCS release from PyPI and its dependencies. No AIPCS account, API key or
hosted service is required. The server communicates over standard input and
output. It opens no network listener.

This plugin uses the default SQLite store and the `local-agent` principal.
Clients with the same data directory and principal can read, change and
delete the same records. History can retain earlier values. Review write
requests in your client. Only connect trusted clients. The context they
retrieve can go to their model provider. Keep secrets and transcripts out.

- macOS uses `~/Library/Application Support/aipcs`.
- Linux uses `$XDG_DATA_HOME/aipcs` or `~/.local/share/aipcs`.

Use one installation method per client. Disable a duplicate manual AIPCS
entry before enabling this plugin. Removing the plugin leaves the store in place.

## Try it across two sessions

1. Ask your agent to remember that Harbour will pilot in Leeds because support is available there. Let it reuse or design a suitable service.
2. In a new session ask which city Harbour chose and why. Ask for the stored evidence without writing anything.
3. If the answer is missing, check the selected principal and data directory before creating another service.

[Installation and troubleshooting](https://github.com/randallcmark/aipcs-mcp/blob/main/docs/client-plugins.md) · [Report an issue](https://github.com/randallcmark/aipcs-mcp/issues)
