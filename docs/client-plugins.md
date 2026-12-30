# Connect AIPCS Local

Use [uv](https://docs.astral.sh/uv/) on macOS or Linux. The client needs
`uvx` on its PATH. Install just one copy of the server in each client.

These commands use the project's GitHub repository or PyPI. They work
independently of a public directory listing. Review the
[launcher](../integrations/aipcs/mcp.json) and
[storage and access details](../integrations/aipcs/README.md) before enabling
the plugin. Every client using the same SQLite directory and principal can
read, change and delete those records. To keep projects separate, configure
distinct data directories with the manual setup instead.

## Codex

Run in a terminal with the Codex CLI installed.

```sh
codex plugin marketplace add randallcmark/aipcs-mcp
codex plugin add aipcs@indigo-blocks
codex plugin list --marketplace indigo-blocks
```

Start a new session. Use `codex mcp list` to check that AIPCS is enabled.

## Claude Code

Run these slash commands in Claude Code.

```text
/plugin marketplace add randallcmark/aipcs-mcp
/plugin install aipcs@indigo-blocks
```

Use `/reload-plugins` or start a fresh session. Check the server with `/mcp`.
For Claude Desktop, use the [manual MCP configuration](../README.md#try-it-across-two-sessions)
in the desktop configuration file instead.

## Grok Build CLI

```sh
grok mcp add aipcs -- uvx --python 3.14 aipcs@0.2.8 serve --profile sqlite --principal-id local-agent
```

The [plugin bundle](../integrations/aipcs) also includes the Grok manifest
and stdio configuration. If you later install the plugin, remove the manual
entry first.

## Google Antigravity

With the Antigravity CLI installed, review the [native manifest](../.antigravity-plugin/plugin.json)
and [server command](../mcp_config.json), then run the following commands.

```sh
agy plugin install https://github.com/randallcmark/aipcs-mcp
agy plugin list --json
```

Check that `aipcs` is enabled and lists one MCP server. Start a new session and
try the [recall check](#verify-recall). This installs directly from GitHub.
If you already configured AIPCS manually, remove the duplicate connection.

## Cursor

Open the MCP settings and edit your user configuration (`~/.cursor/mcp.json`
in Cursor). Merge the `aipcs` entry from the
[installation example](../README.md#try-it-across-two-sessions) into
`mcpServers`, keeping any existing servers. Check that `aipcs` is enabled
in the MCP settings. The [Cursor plugin manifest](../.cursor-plugin/plugin.json)
uses the same [local launcher](../mcp.json) for plugin installations.

## Gemini CLI

```sh
gemini extensions install https://github.com/randallcmark/aipcs-mcp --ref main
gemini mcp list
```

Review the [extension](../gemini-extension.json) before approving it.
Look for a connected `aipcs` server. The extension comes from the main branch
and runs a pinned PyPI release. To remove the extension, run
`gemini extensions uninstall aipcs`. The SQLite data stays on your machine.

## Verify recall

Ask the agent to remember a fictional decision and the reason for it.
In a new session ask for the decision and its rationale without providing
the answer. Try the second step in another client if you want shared memory.
If nothing is found, compare the data directory and principal. If the
server fails to start, check that the client can find `uvx` and allow time for
the first package download. See [first memory](first-memory.md) for an example.
