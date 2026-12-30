"""Start the locked AIPCS Local package with the standard shared profile."""

from aipcs_mcp.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["serve", "--profile", "sqlite", "--principal-id", "local-agent"]))
