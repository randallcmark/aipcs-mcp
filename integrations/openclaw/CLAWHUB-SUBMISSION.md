# ClawHub listing request (review draft)

- **Publisher:** `randallcmark` (confirm the matching publisher in ClawHub)
- **Package:** `@randallcmark/aipcs-openclaw` 0.1.0, **AIPCS Structured Memory**
- **Shelf:** Memory, declared in `openclaw.plugin.json`
- **Summary:** Save and revise structured project decisions, then recall the current record by exact fields with a history of what changed.
- **First release:** Local SQLite over stdio. This is an explicit MCP companion, not a replacement for OpenClaw memory. No transcript capture, network listener, telemetry, stored credentials or recurring background work. Disclose uv's first-use downloads and cache; call out that assistants with tool access can read, modify or delete records.
- **Source:** `randallcmark/aipcs-mcp`, `integrations/openclaw`, pin to the exact public merge SHA once this PR lands. The plugin package carries its own version; it pins the existing AIPCS Python package and does not require a PyPI release.

## Publication after approval

From a clean checkout of the exact public `PIN`, use the official ClawHub CLI and first run local validation and a dry run. Confirm the owner and package identify this listing and that the archive contains just the manifest, entry, launcher, readme and licence/notice. `PIN` below is a placeholder, not a branch name.

```sh
clawhub package validate integrations/openclaw --openclaw-version 2026.12.14
clawhub package publish integrations/openclaw --family code-plugin \
  --owner randallcmark --source-repo randallcmark/aipcs-mcp \
  --source-commit "$PIN" --source-path integrations/openclaw --dry-run
```

When the owner has approved publishing, sign in as the verified ClawHub publisher and run the same publish command without `--dry-run`. Wait for the registry's package checks and confirm the rendered Memory listing and install command before announcing it. No separate upstream documentation PR is required.

[ClawHub publishing](https://docs.openclaw.ai/clawhub/publishing) · [OpenClaw manifest reference](https://docs.openclaw.ai/plugins/manifest)
