"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: temporary Git releases and API responses."""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
from stdio_helpers import ROOT

SPEC = importlib.util.spec_from_file_location(
    "registry_release", ROOT / "scripts/check_registry_release.py"
)
assert SPEC and SPEC.loader
registry = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(registry)


@pytest.mark.parametrize(
    "case", ["at-tag", "later", "lightweight", "unrelated", "changed", "wrong-run", "no-marker"]
)
def test_registry_release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    monkeypatch.chdir(tmp_path)

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], text=True).strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    git("config", "commit.gpgSign", "false")
    git("config", "tag.gpgSign", "false")
    path = Path("server.json")
    path.write_bytes((ROOT / "server.json").read_bytes())
    version = json.loads(path.read_bytes())["version"]
    tag = f"v{version}"
    git("add", "server.json")
    git("commit", "-qm", "Release")
    commit = git("rev-parse", "HEAD")
    if case == "lightweight":
        git("tag", tag)
    else:
        git("tag", "-a", tag, "-m", "Release")
    if case == "unrelated":
        git("checkout", "--orphan", "other")
    if case == "changed":
        path.write_bytes(path.read_bytes() + b"\n")
    if case != "at-tag":
        git("commit", "-qam", "Later change", "--allow-empty")

    real_output = registry.output

    def mock_output(*args: str) -> bytes:
        if args[0] == "git":
            return real_output(*args)
        if args[0] == "gh":
            assert f"head_sha={commit}" in args[-1]
            return json.dumps(
                {
                    "workflow_runs": [
                        {
                            "event": "release",
                            "conclusion": "success",
                            "head_branch": tag,
                            "head_sha": "other" if case == "wrong-run" else commit,
                        }
                    ]
                }
            ).encode()
        assert args[0] == "curl"
        return json.dumps(
            {
                "info": {
                    "name": "aipcs",
                    "version": version,
                    "description": ""
                    if case == "no-marker"
                    else f"<!-- mcp-name: {registry.NAME} -->",
                }
            }
        ).encode()

    monkeypatch.setattr(registry, "output", mock_output)
    if case in ("at-tag", "later"):
        registry.verify_release()
    elif case == "unrelated":
        with pytest.raises(subprocess.CalledProcessError):
            registry.verify_release()
    else:
        with pytest.raises(ValueError):
            registry.verify_release()
