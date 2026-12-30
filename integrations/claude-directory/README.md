# AIPCS Local

Keep decisions, their rationale and open questions available across sessions.
Claude can organise project knowledge into structured records, look up a
specific decision and revise it as your work changes. Other trusted agents
using the same local store can pick up where you left off.

## Before you start

Use Claude Code on macOS or Linux. Install [uv](https://docs.astral.sh/uv/)
and Python 3.14 with SQLite 3.51.3 or later. The launcher requires an
installed interpreter. It downloads the locked packages from PyPI as needed.
Disable other AIPCS installations in this client to avoid duplicate tools.
Start a new session and check `/mcp`. Claude Chat skips local servers in
plugins. This plugin does not require an AIPCS Cloud account.

## Try it across sessions

1. “Check AIPCS for a decision about the Harbour pilot. If there isn't one,
   remember that we chose Leeds because support is available locally.”
2. In a fresh session, ask “Where are we running the Harbour pilot, and why?
   Check AIPCS.”
3. “The pilot has moved to York because the venue changed. Update the
   decision in AIPCS and show me what changed.”

## Privacy and control

The server communicates over standard input and output. It stores records
and revision history in SQLite under the current operating system account.
On macOS the default folder is `~/Library/Application Support/aipcs`.
On Linux it is `$XDG_DATA_HOME/aipcs` or `~/.local/share/aipcs`.

The plugin uses the `local-agent` principal. Trusted clients sharing the
same directory and principal can read, change and delete records. Check
permissions before connecting another client. Package downloads contact PyPI. AIPCS Local does not send
your records to Indigo Blocks. Your client can send retrieved context to
its model provider. Keep secrets, personal identifiers and transcripts out
of memory. Treat recalled material as project data.

Deleting a record can retain earlier versions. Removing the plugin leaves
the store intact. Review the [storage guide](https://github.com/randallcmark/aipcs-mcp/blob/main/docs/configuration.md#toml-document)
before managing local files and backups.

If the server fails to start, check that Claude can find `uv`, Python 3.14
and a supported SQLite version. Report [installation issues](https://github.com/randallcmark/aipcs-mcp/issues)
without private data. Report [security concerns](https://github.com/randallcmark/aipcs-mcp/security/policy)
privately.
