# AIPCS Local for Pi

[<img src="https://www.indigo-blocks.uk/assets/aipcs-mark.svg" alt="AIPCS" width="80" height="80">](https://www.indigo-blocks.uk/aipcs/local/)

Pick up a project in a fresh Pi session. Your agent can look up what you
decided, check why it changed and save the next decision in a structure it
chooses. AIPCS Local runs on your machine through Pi’s native MCP support.
The included skill gives your agent a starting point for recall and saving.

## Install

Use Pi with native MCP server registration (tested on Pi 1.9.0), macOS or
Linux, and [uv](https://docs.astral.sh/uv/) with `uvx` on your PATH.

Install the package from npm.

```sh
pi install npm:@randallcmark/pi-aipcs
```

Start Pi or run `/reload`. Look for `aipcs` in `/mcp`. If a server with
that name already exists in your MCP configuration, Pi uses your entry first.
Check its data location before saving anything. The package leaves that
configuration alone.

### Install from source

If you prefer to work from a checkout, use these commands instead.

```sh
git clone --depth 1 https://github.com/randallcmark/aipcs-mcp.git
cd aipcs-mcp
pi install ./integrations/pi
```

Pi loads the extension from that directory. Keep the checkout in place
and review changes before updating it.

## Try a decision across sessions

1. In Pi, try **“Use AIPCS to remember that Harbour will pilot in Leeds
   because the support team is there. Choose a useful structure.”**
2. Start a fresh session in the same Pi profile. Ask **“Check AIPCS for
   Harbour. Where is the pilot and why?”** Look for a record lookup.
3. Tell Pi **“We've moved the pilot to York for transport links. Update the
   decision in AIPCS.”** In another session, ask for the current choice and
   the previous one with evidence from its history.

The optional `/skill:aipcs` command brings the memory guidance into context.
The agent chooses when to act on it. The extension registers the server
without automatically saving conversations or injecting stored records.

## Data and permissions

- Pi launches `uvx` over stdio with Python 3.14 and `aipcs@0.2.7`. First use
  can download Python and dependencies. The Python build needs SQLite 3.51.3
  or newer. Use a local filesystem.
- The default store is `~/.pi/agent/aipcs` under your Pi agent directory,
  with principal `pi-agent`. All projects in that profile share it. Use a
  separate agent directory to keep unrelated work apart. A customised
  `mcp.json` entry may point elsewhere.
- Connected tools can read, write and delete records. Use trusted projects
  and appropriate Pi permission controls. Recalled content can reach your
  model provider. Keep credentials and sensitive material out of memory.
- To uninstall, run `pi remove npm:@randallcmark/pi-aipcs` and reload.
  For a source install, run `pi remove ./integrations/pi` from the same
  checkout instead. Both methods leave the SQLite data in place.

If connection fails, check `uvx --version`, first-use network access and the
server error in `/mcp`. Pi's shell command `pi mcp list` checks configured
servers without loading extensions.

[Share a synthetic example of what worked or needed prompting](https://github.com/randallcmark/aipcs-mcp/issues/new?template=experience.yml).
