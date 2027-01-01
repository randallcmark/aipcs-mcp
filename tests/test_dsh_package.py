"""SYNTHETIC_FIXTURE. Exercise a profile-specific DSH launcher with local fixtures."""

import json
import sys
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from stdio_helpers import ROOT
from test_registry_install import _exercise_registry_restart

from aipcs_mcp import __version__

BUNDLE = ROOT / "integrations/dsh"


def test_dsh_package() -> None:
    package = json.loads((BUNDLE / "package.json").read_text())
    assert package["name"] == "@randallcmark/dsh-aipcs"
    assert package["dsh"] == {"bundle": {"patch": "./cordis.patch.yml"}}
    assert not package.get("scripts") and not package.get("dependencies")
    assert set(package["files"]) == {"cordis.patch.yml", "README.md", "LICENSE", "NOTICE"}
    for name in package["files"]:
        assert (BUNDLE / name).is_file()
    for name in ("LICENSE", "NOTICE"):
        assert (BUNDLE / name).read_bytes() == (ROOT / name).read_bytes()


def test_dsh_profile_registration() -> None:
    # Pin the whole declarative entry, including the only dynamic expression.
    # Never evaluate JavaScript from a plugin during repository tests.
    assert (
        (BUNDLE / "cordis.patch.yml").read_text()
        == f"""\
- insert:
    - id: mcp-aipcs
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: aipcs
        transport: stdio
        command: uvx
        args:
          - --python
          - '3.14'
          - aipcs@{__version__}
          - serve
          - --profile
          - sqlite
          - --principal-id
          - dsh-agent
          - --sqlite-data-root
          - !!js "dshHomePath('aipcs-' + ctx.get('profileContext').name)"
"""
    )


@pytest.mark.requires_sqlite
def test_dsh_profile_restart_and_isolation(tmp_path: Path) -> None:
    home = tmp_path.resolve()
    home.chmod(0o700)
    # Detect a child interpreter writing bytecode even in a checkout with warm caches.
    cache = home / "bytecode"
    # The helper requires an empty store before each independent save and recall.
    for profile in ("web", "second profile"):
        data = home / f"aipcs-{profile}"
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-B",
                "-m",
                "aipcs_mcp",
                "serve",
                "--profile",
                "sqlite",
                "--principal-id",
                "dsh-agent",
                "--sqlite-data-root",
                str(data),
            ],
            cwd=ROOT,
            env={
                "HOME": str(home),
                "PYTHONPATH": str(ROOT / "src"),
                "PYTHONPYCACHEPREFIX": str(cache),
            },
        )
        _exercise_registry_restart(params)
        assert (data / "registry.sqlite").is_file()
        assert not cache.exists()
