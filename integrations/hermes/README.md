# AIPCS Local for Hermes

[<img src="https://www.indigo-blocks.uk/assets/aipcs-mark.svg" alt="AIPCS" width="80" height="80">](https://www.indigo-blocks.uk/aipcs/local/)

Your Hermes agent can recover a decision in a fresh session, explain what
changed and update the record as the project moves on. AIPCS Local adds
structured memory alongside Hermes’s built-in memory. Your agent chooses
how to organise the records within the boundaries you set.

## Install

Install the community Memory plugin with `hermes plugins install aipcs`.
Review the permissions before enabling it. The first launch can download
Python, AIPCS and its dependencies.

## Requirements

- Linux or macOS, with a current Hermes release that supports portable Agent Plugins v1 stdio packages.
- Astral `uvx` on the Hermes process's PATH, plus access to Python 3.14 and PyPI for the first launch. The AIPCS SQLite backend requires a Python build linked against SQLite 3.51.3 or newer and a local filesystem.

## What runs and where data goes

Hermes launches `uvx` over stdio with an argument list, not a shell. It uses a pinned AIPCS 0.2.8 package, with Python 3.14. If not cached or installed, uv can fetch the Python runtime, package and Python dependencies from their distribution sources. The package does not update its own files or require account credentials. It starts no network listener. The SQLite store uses a private child of Hermes's profile-scoped plugin data directory (`${PLUGIN_DATA}/aipcs`) with the `local-agent` principal. OpenClaw, other Hermes profiles, and a separately configured AIPCS client do not share this store by default. Python and package caches live in the operator's configured uv cache locations.

The bundle declares the AIPCS server as `untrusted` so Hermes applies its approval policy to write-capable tools, including deletion. The setting also covers tools added to the server in future releases. This bundle adds no turn hook, automatic transcript capture, external memory service or automatic recall. Only retain data intended for that profile.

## Try a first memory

After enabling the plugin, ask Hermes to save a synthetic project decision, e.g. “For Harbour, record that the review cap is 10 and the reason is to make review manageable.” Then revise it to 15 with a new rationale. In a new session under the same Hermes profile, ask for the current decision, the previous value and revision evidence. See the [AIPCS first-memory guide](https://github.com/randallcmark/aipcs-mcp/blob/main/docs/first-memory.md) for how explicit save and recall work.
