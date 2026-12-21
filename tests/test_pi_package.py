"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: isolated Pi host and profiles."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from stdio_helpers import ROOT

from aipcs_mcp import __version__

BUNDLE = ROOT / "integrations/pi"


def test_pi_discovery_and_skill() -> None:
    package = json.loads((BUNDLE / "package.json").read_text())
    assert "pi-package" in package["keywords"]
    assert package["pi"] == {"extensions": ["./index.js"], "skills": ["./skills"]}
    assert not package.get("dependencies") and not package.get("scripts")
    for path in package["files"]:
        assert (BUNDLE / path).is_file()
    assert "skills/aipcs/SKILL.md" in package["files"]
    assert "name: aipcs" in (BUNDLE / "skills/aipcs/SKILL.md").read_text()


def test_pi_registers_one_profile_scoped_stdio_server(tmp_path: Path) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Pi requires Node.js")
    # Supply only the public host API used by the extension. Never load a real Pi profile.
    host = tmp_path / "node_modules/@earendil-works/pi-coding-agent"
    host.mkdir(parents=True)
    (host / "package.json").write_text('{"type":"module","exports":"./index.js"}')
    (host / "index.js").write_text("export const getAgentDir = () => process.argv[1];")
    shutil.copyfile(BUNDLE / "index.js", tmp_path / "extension.mjs")
    probe = """
        import activate from "./extension.mjs";
        const calls = [];
        activate({ registerMcpServer: (...args) => calls.push(args) });
        console.log(JSON.stringify(calls));
    """
    for profile in ("first profile", "second"):
        agent_dir = tmp_path / profile
        calls = json.loads(
            subprocess.check_output(
                [node, "--input-type=module", "-e", probe, str(agent_dir)], cwd=tmp_path
            )
        )
        ((name, config),) = calls
        assert name == "aipcs"
        assert config["command"] == "uvx"
        assert config["args"] == [
            "--python",
            "3.14",
            f"aipcs@{__version__}",
            "serve",
            "--profile",
            "sqlite",
            "--principal-id",
            "pi-agent",
            "--sqlite-data-root",
            str(agent_dir / "aipcs"),
        ]
        assert not agent_dir.exists()
