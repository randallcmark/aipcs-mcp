# Release policy and checklist

## Versioning

The package is published on PyPI as `aipcs`. Until `1.0.0`, minor releases
may make breaking changes with explicit release notes. Additive evolution is
preferred, especially for MCP tools, CLI commands, configuration, and storage
migrations.

GitHub is the source of truth. Publishing a GitHub release triggers the existing
[Publish to PyPI workflow](.github/workflows/publish-pypi.yml). It checks that the
release tag matches the package version, builds and attests the distributions,
then publishes through PyPI Trusted Publishing using the `pypi` environment.
Complete the release gates before publishing the GitHub release: package
publication follows automatically through that workflow.

## Before a GitHub release

1. Confirm the working tree is clean and the candidate version and changelog
   are correct. The suite accepts a valid release version; the artifact
   verifier proves that source, wheel, and sdist versions match.
2. Run the manual **Release rehearsal** workflow on the exact candidate commit.
3. Repeat the documented fresh-clone smoke test on macOS and Ubuntu.
4. Review open security reports, dependency alerts, CodeQL findings, and any
   independent review findings. Critical or high-severity security or
   data-integrity issues block release; lower-severity findings are triaged by
   risk and effort.
5. Before changing repository visibility to public, enable GitHub Private
   Vulnerability Reporting, secret scanning/push protection where available,
   and confirm that `SECURITY.md` is current.
6. Run the manual **Package candidate** workflow. It builds distributions and
   records GitHub build provenance attestations for them.
7. Create an annotated `v<VERSION>` tag for the verified candidate and publish
   the GitHub release, including known limitations and migration notes. Monitor
   the triggered **Publish to PyPI** workflow through successful completion.

Normal CI automatically scans reachable Git history for public-hygiene
violations. The manual release rehearsal repeats that scan alongside the
artifact, SQLite, and PostgreSQL checks on the exact candidate commit.

## PyPI publication

Keep the PyPI Trusted Publisher configured for the existing publishing workflow
and `pypi` environment; do not add a long-lived PyPI token to repository secrets.
The workflow publishes only distributions built and attested by GitHub Actions.
After it succeeds, verify the expected version on PyPI and test the normal
package-name invocation:

```text
uvx --from aipcs aipcs --help
```

## Maintenance

Only the latest public release receives best-effort maintenance and security
fixes. There is no response-time SLA, supported backport line, or guaranteed
release cadence. Planned non-security removals should be announced at least one
minor release ahead when feasible; immediate changes remain possible for
security or correctness.

## MCP Registry

When preparing a release, keep the package version, both versions in
`server.json`, the version in `plugin.json`, the `uvx` pin in `mcp.json`
and the README installation example in sync. Keep the
`mcp-name` ownership marker in the packaged README. Verify the manifest with
`mcp-publisher validate server.json`.

After the annotated release tag and PyPI publication are verified, run
**Publish MCP Registry entry** manually on `main`. The workflow uses the version
in `server.json`. The annotated release tag must be in the history of `main`
and the manifest must match that release byte for byte. Later unrelated commits
are fine. The workflow checks for a successful **Publish to PyPI** release run
on that tag and commit, then checks the package and ownership marker on PyPI
before publishing through GitHub OIDC. If the manifest has changed, use the
next verified release for the new entry.
Verify the new listing in the [official registry](https://registry.modelcontextprotocol.io/?q=aipcs).
Test the published README configuration with a temporary home and a fresh
client process. Check that a saved record is discoverable across restarts.

## Client integrations

Sync the versions and pinned launcher in `integrations/aipcs` with the root
Agent Plugins files. Update the versions in `.cursor-plugin/plugin.json`,
`.antigravity-plugin/plugin.json` and `gemini-extension.json`. Copy the same
command and arguments to `gemini-extension.json` and `mcp_config.json`.
Cursor reads the root `mcp.json` directly.

Run `agy plugin validate --json .`. Expect one MCP server. Antigravity uses
the native manifest and `mcp_config.json`, so it can warn that the portable
`plugin.json` and `mcp.json` are ignored. Check for any other findings before
publishing. See [Google’s multi-tool validation guidance](https://antigravity.google/docs/build-plugins/).

Verify the [client installation paths](docs/client-plugins.md)
in isolated profiles and check the Claude Code directory validation. Update
the Grok marketplace pin and generated index after a listed plugin changes.

Keep the Hermes plugin version and launcher in sync with the Python version.
Pi and OpenClaw use independent package versions. When their pinned server
changes, bump each companion version and update its launcher and README.
Keep the data paths and principals stable across upgrades.

After verifying PyPI, publish the Pi package to npm and the OpenClaw package
to ClawHub from the tagged source. Check both published launchers. Update the
Hermes catalogue entry to the release commit and plugin version.

Use **AIPCS Local** wherever a directory supports a display name. Preserve
package IDs, catalogue slugs and commands. Check the public product link and
icon in `server.json` against the published listing, and verify that the
icon matches `assets/aipcs-mark.svg`. Check the README on GitHub, PyPI,
npm and Glama after indexing. A merge alone does not refresh versioned
listings. For local Docker builds, check the image labels with
`docker image inspect` before distributing the image.
