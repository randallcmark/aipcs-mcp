"""SYNTHETIC_FIXTURE. Synthetic fixture provenance: public local install example."""

import json
import os
import re
import sys
import tomllib
from pathlib import Path

import anyio
import pytest
from fixtures import valid_manifest
from mcp import StdioServerParameters
from stdio_helpers import ROOT, async_session, call_envelope, successful

from aipcs_mcp import __version__


def test_local_product_metadata() -> None:
    manifest = json.loads((ROOT / "server.json").read_text())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert manifest["websiteUrl"] == project["urls"]["Homepage"]
    for path in (
        "plugin.json",
        "integrations/hermes/plugin.json",
        "integrations/pi/package.json",
        "integrations/dsh/package.json",
        "integrations/openclaw/package.json",
    ):
        assert json.loads((ROOT / path).read_text())["homepage"] == manifest["websiteUrl"]
    claw = json.loads((ROOT / "integrations/openclaw/openclaw.plugin.json").read_text())
    assert claw["name"] == manifest["title"]
    (icon,) = manifest["icons"]
    assert icon["mimeType"] == "image/svg+xml"
    assert icon["src"].endswith("/assets/aipcs-mark.svg")
    assert (ROOT / "assets/aipcs-mark.svg").is_file()


def test_registry_matches_public_installation() -> None:
    manifest = json.loads((ROOT / "server.json").read_text())
    readme = (ROOT / "README.md").read_text()
    assert f"<!-- mcp-name: {manifest['name']} -->" in readme
    assert (ROOT / ".github/ISSUE_TEMPLATE/experience.yml").is_file()
    (package,) = manifest["packages"]
    assert manifest["version"] == package["version"] == __version__
    assert package["registryType"] == "pypi" and package["identifier"] == "aipcs"
    assert package["transport"] == {"type": "stdio"}
    block = re.search(r"```json\n(.*?)\n```", readme, re.DOTALL)
    assert block
    install = json.loads(block[1])["mcpServers"]["aipcs"]

    plugin = json.loads((ROOT / "plugin.json").read_text())
    config = json.loads((ROOT / "mcp.json").read_text())
    assert plugin["version"] == __version__
    assert plugin["repository"] == manifest["repository"]["url"]
    assert plugin["name"] == package["identifier"]
    assert config["mcpServers"] == {plugin["name"]: {"type": "stdio", **install}}

    def args(key: str) -> list[str]:
        return [arg[field] for arg in package[key] for field in ("name", "value") if field in arg]

    assert install["command"] == package["runtimeHint"] == "uvx"
    assert install["args"] == [
        *args("runtimeArguments"),
        f"aipcs@{__version__}",
        *args("packageArguments"),
    ]


def test_hermes_applies_approval_policy_to_packaged_server() -> None:
    bundle = ROOT / "integrations" / "hermes"
    plugin = json.loads((bundle / "plugin.json").read_text())
    config = json.loads((bundle / "mcp.json").read_text())
    servers = plugin["extensions"]["com.nousresearch.hermes"]["servers"]
    assert set(config["mcpServers"]) == {"aipcs"}
    assert servers["aipcs"]["trust"] == "untrusted"
    assert plugin["version"] == __version__
    assert f"aipcs@{__version__}" in config["mcpServers"]["aipcs"]["args"]


def test_companions_reference_the_current_python_release() -> None:
    for name, launcher in [
        ("pi", "index.js"),
        ("openclaw", "launch.mjs"),
        ("dsh", "cordis.patch.yml"),
    ]:
        bundle = ROOT / "integrations" / name
        for file in [launcher, "README.md"]:
            assert re.findall(r"aipcs@([0-9.]+)", (bundle / file).read_text()) == [__version__]


@pytest.mark.requires_sqlite
def test_registry_server_recalls_from_default_store_after_restart(tmp_path: Path) -> None:
    # Use an isolated home and run the checkout without downloading a package in CI.
    home = tmp_path.resolve()
    home.chmod(0o700)
    package = json.loads((ROOT / "server.json").read_text())["packages"][0]
    args = [
        arg[field]
        for arg in package["packageArguments"]
        for field in ("name", "value")
        if field in arg
    ]
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "aipcs_mcp", *args],
        cwd=ROOT,
        env={
            "HOME": str(home),
            "XDG_DATA_HOME": str(home),
            "PYTHONPATH": str(ROOT / "src"),
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )

    _exercise_registry_restart(params)


def _exercise_registry_restart(params: StdioServerParameters) -> None:
    async def exercise() -> None:
        async def call(name, **kwargs):
            response, failed = await call_envelope(session, "aipcs_" + name, kwargs)
            assert not failed
            return successful(response)

        async with async_session(params) as session:
            assert (await call("bootstrap"))["services"] == []
            service = await call(
                "service_seed",
                domain_name="projects",
                domain_class="project_memory",
                intent_description="Track synthetic project decisions.",
                idempotency_key="registry-seed",
            )
            scope = {"service_id": service["service_id"]}
            manifest = valid_manifest()
            manifest["entities"][0]["attributes"].append({"name": "decision", "type": "string"})
            designed = await call(
                "service_design", **scope, schema=manifest, idempotency_key="registry-design"
            )
            await call(
                "service_materialise",
                **scope,
                expected_service_revision=designed["service_revision"],
                expected_schema_version=designed["schema_version"],
                idempotency_key="registry-materialise",
            )
            await call(
                "record_create",
                **scope,
                entity_name="project",
                record={"title": "Harbour", "decision": "Leeds has local support."},
                idempotency_key="registry-create",
            )

        async with async_session(params) as session:
            (recalled,) = (await call("bootstrap"))["services"]
            results = await call(
                "record_search",
                service_id=recalled["service_id"],
                entity_name="project",
                filters={"title": "Harbour"},
            )
            (record,) = results["records"]
            assert record["fields"]["decision"] == "Leeds has local support."

    anyio.run(exercise)


def test_client_marketplaces_use_the_release_launcher() -> None:
    def read(path: str) -> dict:
        return json.loads((ROOT / path).read_text())

    portable = read("plugin.json")
    config = read("mcp.json")
    bundle = "integrations/aipcs"
    packaged = read(f"{bundle}/plugin.json")
    assert packaged.pop("extensions")["com.openai"]["interface"]["displayName"] == "AIPCS Local"
    assert packaged == portable
    assert read(f"{bundle}/mcp.json") == config
    assert read(f"{bundle}/.mcp.json") == {"mcpServers": config["mcpServers"]}
    for client in ("claude", "grok"):
        meta = read(f"{bundle}/.{client}-plugin/plugin.json")
        for field in ("name", "version", "repository", "homepage", "license"):
            assert meta[field] == portable[field]
    assert (ROOT / bundle / ".claude-plugin/icon.svg").read_bytes() == (
        ROOT / "assets/aipcs-mark.svg"
    ).read_bytes()

    codex = read(".agents/plugins/marketplace.json")
    claude = read(".claude-plugin/marketplace.json")
    assert codex["name"] == claude["name"] == "indigo-blocks"
    (codex_entry,) = codex["plugins"]
    (claude_entry,) = claude["plugins"]
    assert codex_entry["name"] == claude_entry["name"] == portable["name"]
    assert codex_entry["source"] == {"source": "local", "path": "./" + bundle}
    assert claude_entry["source"] == "./" + bundle
    launch = config["mcpServers"]["aipcs"]
    example = "grok mcp add aipcs -- " + " ".join([launch["command"], *launch["args"]])
    assert example in (ROOT / "docs/client-plugins.md").read_text()


def test_editor_and_cli_manifests_share_the_local_launcher() -> None:
    portable = json.loads((ROOT / "plugin.json").read_text())
    cursor = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text())
    gemini = json.loads((ROOT / "gemini-extension.json").read_text())
    google = json.loads((ROOT / ".antigravity-plugin/plugin.json").read_text())
    for field in ("name", "version", "description"):
        assert cursor[field] == gemini[field] == google[field] == portable[field]
    assert cursor["displayName"] == google["displayName"] == "AIPCS Local"
    assert google["logo"] == "assets/aipcs-mark.svg"
    assert 1 <= len(google["suggestedPrompts"]) <= 3
    assert cursor["logo"] == "./assets/aipcs-mark.svg"
    assert cursor["mcpServers"] == "./mcp.json"
    servers = json.loads((ROOT / cursor["mcpServers"]).read_text())["mcpServers"]
    (name,) = servers
    assert name == portable["name"]
    assert gemini["mcpServers"] == {
        name: {"command": servers[name]["command"], "args": servers[name]["args"]}
    }
    assert json.loads((ROOT / "mcp_config.json").read_text()) == {
        "mcpServers": gemini["mcpServers"]
    }


def test_claude_directory_bundle_uses_locked_pypi_wheels() -> None:
    bundle = ROOT / "integrations/claude-directory"
    manifest = json.loads((bundle / ".claude-plugin/plugin.json").read_text())
    assert manifest["name"] == "aipcs"
    assert set(manifest["network"]["hosts"]) == {"pypi.org", "files.pythonhosted.org"}
    assert (bundle / ".claude-plugin/icon.svg").read_bytes() == (
        ROOT / "assets/aipcs-mark.svg"
    ).read_bytes()
    project = tomllib.loads((bundle / "pyproject.toml").read_text())
    assert set(project) == {"project"}
    assert project["project"]["version"] == manifest["version"]
    packages = tomllib.loads((bundle / "uv.lock").read_text())["package"]
    locked = {pkg["name"]: pkg for pkg in packages}
    # A directory bundle can pin only a version that is already on PyPI.
    pin = locked["aipcs"]["version"]
    assert project["project"]["dependencies"] == [f"aipcs=={pin}"]
    root = locked.pop(project["project"]["name"])
    assert root["source"] == {"virtual": "."}
    assert root["version"] == manifest["version"]
    assert root["metadata"]["requires-dist"] == [{"name": "aipcs", "specifier": f"=={pin}"}]
    for pkg in locked.values():
        assert pkg["source"] == {"registry": "https://pypi.org/simple"}
        assert pkg["wheels"]
        for wheel in pkg["wheels"]:
            assert wheel["url"].startswith("https://files.pythonhosted.org/")
            assert re.fullmatch("sha256:[0-9a-f]{64}", wheel["hash"])
    plugin = "${CLAUDE_PLUGIN_ROOT}"
    launcher = json.loads((bundle / ".mcp.json").read_text())
    assert launcher["mcpServers"] == {
        "aipcs": {
            "command": "uv",
            "args": [
                "run",
                "--directory",
                plugin,
                "--project",
                plugin,
                "--frozen",
                "--isolated",
                "--no-dev",
                "--no-build",
                "--no-config",
                "--no-python-downloads",
                f"{plugin}/server.py",
            ],
        }
    }


@pytest.mark.skipif(
    os.environ.get("AIPCS_TEST_CLAUDE_DIRECTORY") != "1",
    reason="opt in to downloading the published Claude plugin dependencies",
)
def test_claude_directory_restart(tmp_path: Path) -> None:
    bundle = ROOT / "integrations/claude-directory"
    launch = json.loads((bundle / ".mcp.json").read_text())["mcpServers"]["aipcs"]
    home = tmp_path.resolve()
    home.chmod(0o700)
    params = StdioServerParameters(
        command=launch["command"],
        args=[arg.replace("${CLAUDE_PLUGIN_ROOT}", str(bundle)) for arg in launch["args"]],
        cwd=home,
        env={
            "HOME": str(home),
            "XDG_DATA_HOME": str(home),
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    _exercise_registry_restart(params)
