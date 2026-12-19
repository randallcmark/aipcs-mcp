"""Verify that the registry entry on main belongs to a published AIPCS release."""

import json
import re
import subprocess
from pathlib import Path

NAME = "io.github.randallcmark/aipcs-mcp"
REPO = "randallcmark/aipcs-mcp"


def output(*args: str) -> bytes:
    return subprocess.check_output(args)


def verify_release() -> None:
    data = Path("server.json").read_bytes()
    manifest = json.loads(data)
    version = manifest["version"]
    if manifest["name"] != NAME or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Unexpected MCP name or version")
    (package,) = manifest["packages"]
    if (package["registryType"], package["identifier"], package["version"]) != (
        "pypi",
        "aipcs",
        version,
    ):
        raise ValueError("Expected the matching aipcs package on PyPI")

    tag = f"v{version}"
    ref = f"refs/tags/{tag}"
    if output("git", "cat-file", "-t", ref).strip() != b"tag":
        raise ValueError("Expected an annotated release tag")
    commit = output("git", "rev-parse", ref + "^{commit}").decode().strip()
    output("git", "merge-base", "--is-ancestor", commit, "HEAD")
    if output("git", "show", f"{commit}:server.json") != data:
        raise ValueError(f"server.json differs from {tag}")

    runs = json.loads(
        output(
            "gh",
            "api",
            f"repos/{REPO}/actions/workflows/publish-pypi.yml/runs"
            f"?event=release&status=success&head_sha={commit}",
        )
    )
    if not any(
        run["head_sha"] == commit
        and run["head_branch"] == tag
        and run["event"] == "release"
        and run["conclusion"] == "success"
        for run in runs["workflow_runs"]
    ):
        raise ValueError(f"No successful PyPI release run for {tag} at {commit}")

    info = json.loads(
        output("curl", "-fsSL", "--retry", "3", f"https://pypi.org/pypi/aipcs/{version}/json")
    )["info"]
    if (info["name"], info["version"]) != ("aipcs", version) or (
        f"<!-- mcp-name: {NAME} -->" not in info["description"]
    ):
        raise ValueError("PyPI package or MCP ownership marker does not match")
    print(f"Verified {NAME} at {tag} ({commit})")


if __name__ == "__main__":
    verify_release()
