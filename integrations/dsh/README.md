# AIPCS Local for DeepSeek Harness

[<img src="https://www.indigo-blocks.uk/assets/aipcs-mark.svg" alt="AIPCS" width="80" height="80">](https://www.indigo-blocks.uk/aipcs/local/)

Keep project decisions, the reasons behind them and open questions available
to your next DSH session. AIPCS runs locally through the harness’s built-in
MCP client. No AIPCS Cloud account is needed.

## Install

Use a DSH profile with the built-in MCP client on macOS or Linux. Install
[uv](https://docs.astral.sh/uv/) and make sure the harness can find
`uvx` on its PATH. The bundle uses the profile context and home path helpers
available in DSH 0.4.0-rc.2.

For the web profile, run the following and restart the profile. Substitute
your own profile name for `web` in every command if you use another profile.

```sh
dsh plugin --profile web add @randallcmark/dsh-aipcs
dsh web --dump-config
```

Check for one `mcp-aipcs` entry. Avoid a second server named `aipcs`.
The first connection can download Python 3.14, `aipcs@0.2.8` and its
dependencies. If startup fails, check that uvx works from the same
environment and that the DSH home is a writable, owner-controlled local
directory without symlinks. Restart after correcting the problem.

To try a checkout before installing from npm, run `npm pack --ignore-scripts`
in `integrations/dsh` and pass the absolute path of the resulting tarball to
`dsh plugin --profile web add` instead of the package name.

## Try it across two sessions

> Check AIPCS for existing project decisions. Save the decision to limit the
> Harbour pilot to ten sites because of support capacity. Use a structure
> that will help us pick it up later.

Start a fresh conversation in the same profile.

> Look up the Harbour pilot in AIPCS. What limit did we agree and why?

The agent can discover and organise the memory using the AIPCS tools.
For a read-only connection check, ask it to call
`mcp__aipcs__aipcs_bootstrap` and report available services without writing.
An empty list is normal for a new store.

## Storage and removal

The only plugin configuration is a Cordis patch. It starts one stdio server
with the SQLite profile and principal `dsh-agent`. Its data lives in
`$DSH_HOME/aipcs-<profile>`, normally `~/.dsh/aipcs-web` for web, outside
the replaceable profile directory. A different profile name or DSH home
selects a different store. Reusing a name in the same home reopens its data.

All agents in a profile can access that memory, including earlier revisions.
Separate directories do not isolate processes running as the same OS user.
Tool results may be sent to your configured model provider. Keep credentials,
sensitive records and private transcripts out of memory.

```sh
dsh plugin --profile web remove @randallcmark/dsh-aipcs
```

Restart DSH to unload the tools. Removing the plugin leaves the data
directory in place. Back up the store with all writers stopped before
removing your DSH home or moving the data.
