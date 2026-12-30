"""Fast stdlib-only unit coverage for the manual release-rehearsal command."""

from __future__ import annotations

import importlib.util
import os
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_release.py"


@pytest.fixture(scope="module")
def verifier():
    spec = importlib.util.spec_from_file_location("release_verifier_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _repository(tmp_path: Path) -> Path:
    root = tmp_path / "source"
    root.mkdir()
    _git(root, "init")
    _git(root, "config", "user.email", "release-test@example.invalid")
    _git(root, "config", "user.name", "Release Test")
    (root / ".gitignore").write_text("*.sqlite\n.venv/\ncache/\n", encoding="utf-8")
    (root / "tracked.txt").write_text("initial\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-m", "initial")
    (root / "tracked.txt").write_text("dirty tracked content\n", encoding="utf-8")
    (root / "new.txt").write_text("untracked source\n", encoding="utf-8")
    (root / "ignored.sqlite").write_text("not source\n", encoding="utf-8")
    (root / ".venv").mkdir()
    (root / ".venv" / "ignored.txt").write_text("not source\n", encoding="utf-8")
    (root / "cache").mkdir()
    (root / "cache" / "ignored.txt").write_text("not source\n", encoding="utf-8")
    return root


def test_intended_set_keeps_dirty_and_untracked_but_excludes_ignored(
    tmp_path: Path, verifier
) -> None:
    root = _repository(tmp_path)
    paths = verifier.intended_source_paths(root, environment=verifier.scrubbed_environment({}))
    relative = {path.relative_to(root).as_posix() for path in paths}
    assert {".gitignore", "tracked.txt", "new.txt"} <= relative
    assert "ignored.sqlite" not in relative
    assert ".venv/ignored.txt" not in relative
    assert (root / "tracked.txt").read_text(encoding="utf-8") == "dirty tracked content\n"


def test_generated_checkout_artifacts_excludes_known_development_metadata(
    tmp_path: Path, verifier
) -> None:
    root = tmp_path / "source"
    (root / ".git" / "__pycache__").mkdir(parents=True)
    (root / ".venv" / "lib").mkdir(parents=True)
    (root / ".venv" / "lib" / "ignored.pyc").write_bytes(b"ignored")
    egg_info = root / "src" / "aipcs_mcp.egg-info"
    egg_info.mkdir(parents=True)
    (egg_info / "PKG-INFO").write_text("generated", encoding="utf-8")
    unrelated_egg_info = root / "vendor" / "other.egg-info"
    unrelated_egg_info.mkdir(parents=True)
    (unrelated_egg_info / "PKG-INFO").write_text("generated", encoding="utf-8")
    (root / "src" / "__pycache__").mkdir(parents=True)
    (root / "src" / "__pycache__" / "module.pyc").write_bytes(b"generated")
    (root / ".mypy_cache").mkdir()
    (root / "coverage.xml").write_text("generated", encoding="utf-8")
    (root / "module.py~").write_text("generated", encoding="utf-8")
    (root / "state.sqlite").write_bytes(b"generated")
    (root / ".data-local").mkdir()
    (root / ".data-local" / "state.json").write_text("private", encoding="utf-8")
    (root / "transcripts").mkdir()
    (root / "transcripts" / "agent-session.txt").write_text("private", encoding="utf-8")
    (root / "private-data").mkdir()
    (root / "private-data" / "snapshot.json").write_text("private", encoding="utf-8")
    (root / "notes-session.json").write_text("private", encoding="utf-8")
    (root / ".env.example").write_text("documented configuration", encoding="utf-8")
    (root / ".env.local").write_text("private", encoding="utf-8")
    (root / ".netrc").write_text("private", encoding="utf-8")
    (root / "credentials.yaml").write_text("private", encoding="utf-8")
    (root / "id_ed25519").write_text("private", encoding="utf-8")
    (root / "AGENTS.md").write_text("private", encoding="utf-8")
    public_example = root / "examples" / "agent-instructions" / "AGENTS.md"
    public_example.parent.mkdir(parents=True)
    public_example.write_text("public example", encoding="utf-8")

    relative = {
        path.relative_to(root).as_posix() for path in verifier.generated_checkout_artifacts(root)
    }
    assert relative == {
        ".data-local",
        ".env.local",
        ".netrc",
        ".mypy_cache",
        "AGENTS.md",
        "coverage.xml",
        "credentials.yaml",
        "id_ed25519",
        "module.py~",
        "notes-session.json",
        "private-data",
        "src/__pycache__",
        "state.sqlite",
        "transcripts",
        "vendor/other.egg-info",
    }
    with pytest.raises(
        verifier.ReleaseVerificationError,
        match="generated, database, or private",
    ):
        verifier.require_clean_checkout_artifacts(root)


def test_release_workspace_canonicalises_a_system_style_intermediate_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verifier
) -> None:
    actual_parent = tmp_path / "actual-parent"
    workspace = actual_parent / "workspace"
    workspace.mkdir(mode=0o700, parents=True)
    linked_parent = tmp_path / "linked-parent"
    linked_parent.symlink_to(actual_parent, target_is_directory=True)
    presented = linked_parent / workspace.name
    monkeypatch.setattr(verifier.tempfile, "mkdtemp", lambda **_: str(presented))

    canonical = verifier.create_workspace()

    assert canonical == workspace.resolve(strict=True)
    assert canonical.is_dir()


def test_clean_copy_preserves_content_and_mode_with_distinct_inodes(
    tmp_path: Path, verifier
) -> None:
    root = _repository(tmp_path)
    executable = root / "new.txt"
    executable.chmod(0o744)
    copied = verifier.make_clean_copy(
        root,
        tmp_path / "workspace",
        environment=verifier.scrubbed_environment({}),
    )
    copied_file = copied.root / "new.txt"
    assert copied_file.read_text(encoding="utf-8") == "untracked source\n"
    assert stat.S_IMODE(copied_file.stat().st_mode) == 0o744
    assert (copied.root / "ignored.sqlite").exists() is False
    assert (copied.root / ".git").is_dir()
    assert not (root / "new.txt").samefile(copied_file)
    _git(copied.root, "fsck", "--no-dangling")
    verifier.assert_distinct_inodes(copied)


def test_inode_check_rejects_a_deliberate_hard_link(tmp_path: Path, verifier) -> None:
    root = tmp_path / "source"
    destination = tmp_path / "destination"
    root.mkdir()
    destination.mkdir()
    source = root / "file.txt"
    source.write_text("source", encoding="utf-8")
    linked = destination / "different-name.txt"
    os.link(source, linked)
    copy = verifier.CleanCopy(destination, (source,), (linked,))
    with pytest.raises(verifier.ReleaseVerificationError, match="hard-linked"):
        verifier.assert_distinct_inodes(copy)


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="platform has no symbolic links")
def test_clean_copy_rejects_symlink_source_entries(tmp_path: Path, verifier) -> None:
    root = _repository(tmp_path)
    target = root / "tracked.txt"
    link = root / "new-link.txt"
    link.symlink_to(target)
    _git(root, "add", "new-link.txt")
    with pytest.raises(verifier.ReleaseVerificationError, match="regular source files only"):
        verifier.make_clean_copy(
            root,
            tmp_path / "workspace",
            environment=verifier.scrubbed_environment({}),
        )


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="platform has no symbolic links")
def test_clean_copy_rejects_symlinked_source_ancestor(tmp_path: Path, verifier) -> None:
    root = _repository(tmp_path)
    nested = root / "nested"
    nested.mkdir()
    tracked = nested / "tracked.txt"
    tracked.write_text("inside repository\n", encoding="utf-8")
    _git(root, "add", "nested/tracked.txt")
    _git(root, "commit", "-m", "add nested file")
    tracked.unlink()
    nested.rmdir()
    external = tmp_path / "external"
    external.mkdir()
    (external / "tracked.txt").write_text("outside repository\n", encoding="utf-8")
    nested.symlink_to(external, target_is_directory=True)

    with pytest.raises(verifier.ReleaseVerificationError, match="ancestors"):
        verifier._require_regular_file(nested / "tracked.txt", root)
    with pytest.raises(verifier.ReleaseVerificationError):
        verifier.make_clean_copy(
            root,
            tmp_path / "workspace",
            environment=verifier.scrubbed_environment({}),
        )


def test_clean_copy_rejects_git_alternates(tmp_path: Path, verifier) -> None:
    root = _repository(tmp_path)
    alternates = root / ".git" / "objects" / "info" / "alternates"
    alternates.parent.mkdir(parents=True, exist_ok=True)
    alternates.write_text("/private/hidden-object-store\n", encoding="utf-8")
    with pytest.raises(verifier.ReleaseVerificationError, match="alternates"):
        verifier.make_clean_copy(
            root,
            tmp_path / "workspace",
            environment=verifier.scrubbed_environment({}),
        )


def test_discover_artifacts_requires_exact_wheel_and_sdist(tmp_path: Path, verifier) -> None:
    (tmp_path / "aipcs_mcp-0.whl").write_bytes(b"wheel")
    (tmp_path / "aipcs_mcp-0.tar.gz").write_bytes(b"sdist")
    (tmp_path / ".gitignore").write_text("*\n", encoding="utf-8")
    artifacts = verifier.discover_artifacts(tmp_path)
    assert artifacts.wheel.name.endswith(".whl")
    (tmp_path / "extra.txt").write_text("unexpected", encoding="utf-8")
    with pytest.raises(verifier.ReleaseVerificationError, match="exactly one wheel"):
        verifier.discover_artifacts(tmp_path)


def test_scrubbing_redaction_and_cleanup_are_bounded(tmp_path: Path, verifier) -> None:
    environment = verifier.scrubbed_environment(
        {
            "PYTHONPATH": "bad",
            "PYTHONHOME": "bad",
            "VIRTUAL_ENV": "bad",
            "CONDA_PREFIX": "bad",
            "KEEP": "yes",
        }
    )
    assert all(
        key not in environment
        for key in (
            "PYTHONPATH",
            "PYTHONHOME",
            "VIRTUAL_ENV",
            "CONDA_PREFIX",
            "GIT_DIR",
            "GIT_WORK_TREE",
        )
    )
    assert environment["UV_OFFLINE"] == "1"
    assert environment["PYTHONNOUSERSITE"] == "1"
    assert environment["PYTHONDONTWRITEBYTECODE"] == "1"
    assert environment["KEEP"] == "yes"
    staged = verifier.stage_environment(environment, tmp_path / "external-uv-environment")
    assert staged["UV_PROJECT_ENVIRONMENT"] == str(tmp_path / "external-uv-environment")
    hidden = verifier.redact_text(f"{tmp_path}/secret " + "x" * 8_000, (tmp_path,))
    assert str(tmp_path) not in hidden
    assert "<redacted-path>" in hidden
    assert len(hidden) <= verifier.MAX_OUTPUT_CHARS + len("\n[output truncated]")
    diagnostic = verifier.redact_text(
        f"{tmp_path}/first " + "x" * 8_000 + f" {tmp_path}/last ROOT_CAUSE",
        (tmp_path,),
    )
    assert diagnostic.startswith("<redacted-path>/first")
    assert diagnostic.endswith("<redacted-path>/last ROOT_CAUSE")
    assert "[output truncated]" in diagnostic
    assert len(diagnostic) <= verifier.MAX_OUTPUT_CHARS
    assert str(tmp_path) not in diagnostic
    removable = tmp_path / "remove"
    removable.mkdir()
    assert verifier.cleanup_workspace(removable, failed=False, keep_failed_workdir=True) is True
    assert not removable.exists()
    retained = tmp_path / "retain"
    retained.mkdir()
    assert verifier.cleanup_workspace(retained, failed=True, keep_failed_workdir=True) is False
    assert retained.exists()


def test_postgresql_release_environment_rejects_ambient_database_selection(verifier) -> None:
    environment = verifier.postgresql_release_environment(
        {
            "KEEP": "yes",
            "PGHOST": "maintainer-host",
            "PGSERVICE": "maintainer-service",
            "POSTGRES_PASSWORD": "maintainer-secret",
            "AIPCS_POSTGRES_DSN_ENV": "AIPCS_MAINTAINER_DSN",
            "AIPCS_POSTGRES_TEST_IMAGE": "untrusted-image",
            "AIPCS_RELEASE_POSTGRES_DSN": "postgresql://ambient-secret@host/database",
            "DATABASE_URL": "postgresql://maintainer-secret@host/database",
        }
    )
    assert environment["KEEP"] == "yes"
    assert "PGHOST" not in environment
    assert "PGSERVICE" not in environment
    assert "POSTGRES_PASSWORD" not in environment
    assert "AIPCS_POSTGRES_DSN_ENV" not in environment
    assert "AIPCS_POSTGRES_TEST_IMAGE" not in environment
    assert "AIPCS_RELEASE_POSTGRES_DSN" not in environment
    assert "DATABASE_URL" not in environment


def test_postgresql_release_container_requires_local_image_and_exact_id_cleanup(verifier) -> None:
    commands: list[tuple[tuple[str, ...], str | None]] = []
    container_id = "a" * 64

    def runner(command, *, input_text=None):
        command_tuple = tuple(command)
        commands.append((command_tuple, input_text))
        if command_tuple[:3] == ("docker", "image", "inspect"):
            return "sha256:local-only\n"
        if command_tuple[:2] == ("docker", "run"):
            return f"{container_id}\n"
        if command_tuple[:2] == ("docker", "port"):
            return "127.0.0.1:45678\n"
        return ""

    fixture = verifier.DisposablePostgreSQLRelease("16", runner=runner)
    target = fixture.start()
    fixture.close()

    assert target.host == "127.0.0.1"
    assert target.port == 45678
    inspect, run, port, ready, provision, cleanup = [command for command, _ in commands]
    assert inspect[:3] == ("docker", "image", "inspect")
    assert "--pull=never" in run
    assert all(command[0][1] not in {"pull", "ps", "compose"} for command in commands)
    assert port == ("docker", "port", container_id, "5432/tcp")
    assert ready[:3] == ("docker", "exec", container_id)
    assert provision[:3] == ("docker", "exec", "--interactive")
    assert provision[-1] == f"--dbname={target.database}"
    assert "NOSUPERUSER" in (commands[4][1] or "")
    assert "GRANT CONNECT, CREATE ON DATABASE" in (commands[4][1] or "")
    assert cleanup == ("docker", "container", "rm", "--force", container_id)


def test_postgresql_config_probe_failure_discards_secret_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, verifier
) -> None:
    secret = "postgresql://runtime:synthetic-secret@127.0.0.1/private"
    target = verifier.PostgreSQLReleaseTarget("127.0.0.1", 5432, "db", "runtime", "password")
    monkeypatch.setattr(
        verifier,
        "run_stage",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            verifier.ReleaseVerificationError(secret)
        ),
    )
    with pytest.raises(verifier.ReleaseVerificationError) as raised:
        verifier.run_postgresql_config_redaction(
            Path(sys.executable),
            tmp_path,
            tmp_path / "aipcs",
            "principal",
            target,
            environment={"KEEP": "yes"},
            redaction_roots=(tmp_path,),
        )
    assert str(raised.value) == "Installed PostgreSQL config redaction failed."
    assert secret not in str(raised.value)


def test_postgresql_verifier_mode_dispatches_without_a_dsn(
    monkeypatch: pytest.MonkeyPatch, verifier
) -> None:
    calls: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        verifier,
        "verify_postgresql_integration",
        lambda **kwargs: calls.append((kwargs["postgres_major"], kwargs["keep_failed_workdir"])),
    )
    assert verifier.main(["--postgres-integration", "--postgres-major", "18"]) == 0
    assert calls == [("18", False)]


def test_postgresql_stdio_probe_covers_public_workflow_without_embedded_dsn(verifier) -> None:
    program = verifier._postgresql_stdio_probe_program()
    for tool in (
        "aipcs_bootstrap",
        "aipcs_service_seed",
        "aipcs_service_design",
        "aipcs_service_materialise",
        "aipcs_record_create",
        "aipcs_record_get",
        "aipcs_record_list",
        "aipcs_record_search",
        "aipcs_record_update",
        "aipcs_record_history",
        "aipcs_branch_create",
        "aipcs_branch_list",
        "aipcs_branch_update",
        "aipcs_branch_assign_records",
        "aipcs_service_summary",
        "aipcs_maintenance_scan",
        "aipcs_service_evolve",
    ):
        assert tool in program
    assert 'mode="restart"' in program
    assert 'mode="isolation"' in program
    assert "postgresql://" not in program
    assert "AIPCS_RELEASE_POSTGRES_DSN" in program


def test_postgresql_admin_cli_probe_covers_both_transfer_directions(verifier) -> None:
    program = verifier._postgresql_admin_cli_smoke_program()
    compile(program, "postgresql_admin_cli_smoke.py", "exec")
    for command in (
        '"status"',
        '"doctor"',
        '"storage"',
        '"maintenance"',
        '"suspend"',
        '"archive"',
        '"purge"',
        '"export"',
        '"import"',
    ):
        assert command in program
    assert '"source_backend"] == "postgresql"' in program
    assert '"source_backend"] == "sqlite"' in program
    assert '"--dry-run"' in program
    assert '"--confirm-service-id"' in program
    assert "POSTGRES_ADMIN_CLI_OK" in program
    assert "postgresql://" not in program
    assert "AIPCS_RELEASE_POSTGRES_DSN" in program


def test_cleanup_failure_blocks_success_without_masking_an_existing_failure(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def fail_cleanup(_path: Path) -> None:
        raise OSError("private cleanup detail")

    monkeypatch.setattr(verifier.shutil, "rmtree", fail_cleanup)
    with pytest.raises(verifier.ReleaseVerificationError, match="cleanup failed"):
        verifier.cleanup_workspace(workspace, failed=False, keep_failed_workdir=False)
    assert verifier.cleanup_workspace(workspace, failed=True, keep_failed_workdir=False) is False


def test_dirty_summary_names_base_commit_and_hashes_intended_source(
    tmp_path: Path, verifier
) -> None:
    root = _repository(tmp_path)
    environment = verifier.scrubbed_environment({})
    paths = verifier.intended_source_paths(root, environment=environment)
    digest = verifier.intended_source_sha256(root, paths)
    assert verifier._source_state(root, environment=environment) == "dirty"
    wheel = tmp_path / "candidate.whl"
    sdist = tmp_path / "candidate.tar.gz"
    wheel.write_bytes(b"wheel")
    sdist.write_bytes(b"sdist")
    artifacts = verifier.ArtifactSet(wheel, sdist)
    summary = verifier._summary("abc123", "dirty", digest, artifacts, artifacts)
    assert summary.startswith(
        "release verification passed for dirty source tree based on commit abc123"
    )
    assert f"source_state=dirty intended_source_sha256={digest}" in summary
    assert "passed for commit abc123" not in summary
    (root / "new.txt").write_text("changed source\n", encoding="utf-8")
    changed = verifier.intended_source_sha256(
        root, verifier.intended_source_paths(root, environment=environment)
    )
    assert changed != digest


def test_exact_tip_requires_clean_head_bytes(tmp_path: Path, verifier) -> None:
    root = _repository(tmp_path)
    environment = verifier.scrubbed_environment({})
    with pytest.raises(
        verifier.ReleaseVerificationError,
        match="exact-tip verification requires a clean source checkout",
    ):
        verifier.require_exact_tip(root, environment=environment)

    _git(root, "add", "tracked.txt", "new.txt")
    _git(root, "commit", "-m", "candidate")
    expected = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert verifier.require_exact_tip(root, environment=environment) == expected

    (root / "untracked-after-candidate.txt").write_text("dirty\n", encoding="utf-8")
    with pytest.raises(
        verifier.ReleaseVerificationError,
        match="exact-tip verification requires a clean source checkout",
    ):
        verifier.require_exact_tip(root, environment=environment)


def test_exact_tip_rejects_mutation_during_source_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verifier
) -> None:
    root = _repository(tmp_path)
    _git(root, "add", "tracked.txt", "new.txt")
    _git(root, "commit", "-m", "candidate")
    workspace = tmp_path / "release-workspace"
    workspace.mkdir(mode=0o700)

    monkeypatch.setattr(verifier, "require_local_preconditions", lambda _root: "uv")
    monkeypatch.setattr(verifier, "require_uvx", lambda: "uvx")
    monkeypatch.setattr(verifier, "require_clean_checkout_artifacts", lambda _root: None)
    monkeypatch.setattr(verifier, "create_workspace", lambda: workspace)

    def mutate_during_gates(*_args: object, **_kwargs: object) -> tuple[object, ...]:
        (root / "tracked.txt").write_text("changed during gates\n", encoding="utf-8")
        return ()

    monkeypatch.setattr(verifier, "run_source_gates", mutate_during_gates)

    with pytest.raises(
        verifier.ReleaseVerificationError,
        match="exact-tip verification requires a clean source checkout",
    ):
        verifier.verify_release(root, exact_tip=True)

    assert not workspace.exists()


def test_origin_rule_rejects_source_and_non_site_imports(tmp_path: Path, verifier) -> None:
    site_packages = tmp_path / "venv" / "site-packages"
    installed = site_packages / "aipcs_mcp" / "__init__.py"
    installed.parent.mkdir(parents=True)
    installed.write_text("", encoding="utf-8")
    source = tmp_path / "source"
    source.mkdir()
    source_import = source / "aipcs_mcp" / "__init__.py"
    source_import.parent.mkdir()
    source_import.write_text("", encoding="utf-8")
    assert verifier.origin_is_isolated(installed, (site_packages,), (source,), ("/usr/lib",))
    assert not verifier.origin_is_isolated(
        source_import, (site_packages,), (source,), ("/usr/lib",)
    )
    assert not verifier.origin_is_isolated(installed, (site_packages,), (source,), (str(source),))


def test_wheel_and_sdist_origin_probes_use_distinct_working_directories(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    working_directories: list[Path] = []

    def fake_stage(*_args, cwd, **_kwargs):
        working_directories.append(cwd)
        return verifier.StageResult("installed import origin")

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.prove_site_packages_import(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            tmp_path / "source",
            tmp_path / "copy",
            name=name,
            environment={},
            redaction_roots=(),
        )

    assert working_directories == [
        tmp_path / "wheel-origin-probe",
        tmp_path / "sdist-origin-probe",
    ]


def test_embedded_client_is_syntactically_valid(verifier) -> None:
    program = verifier._smoke_client_program()
    compile(program, "installed_smoke_client.py", "exec")
    assert "import aipcs_mcp" not in program
    assert "metadata_fields" in program
    assert '"service_revision", "recovery_state"' in program
    assert 'features"]["materialisation_lifecycle"] is True' in program
    assert '"aipcs_mcp_contract"] == "1.2.0"' in program
    assert "assert names == tool_names and len(names) == 21" in program
    assert '"aipcs_service_materialise"' in program
    assert '"aipcs_service_evolve"' in program
    assert '"aipcs_record_create"' in program
    assert '"aipcs_record_search"' in program
    assert '"aipcs_record_history"' in program
    assert '"aipcs_service_summary"' in program
    assert '"aipcs_branch_assign_records"' in program
    assert '"aipcs_maintenance_scan"' in program
    assert 'features"]["registry_lifecycle"] is True' in program
    assert 'features"]["record_runtime"] is True' in program
    assert 'features"]["discovery_topology"] is True' in program
    assert "downgrade_exact_r3_to_r2(database)" in program
    assert '["data_status"] == "migration_required"' in program
    assert '"storage_migration_required"' in program
    assert "assert database.read_bytes() == before" in program
    assert '"__aipcs_record_branch"' in program
    assert '"changed_fingerprint"' in program
    assert '"stale_revision"' in program
    assert '"stale_record_version"' in program
    assert '(4, "primary_move")' in program
    assert 'result["unbranched_record_count"] == 1' in program
    assert 'json.loads(state_path.read_text(encoding="utf-8")) == state' in program
    assert 'mode == "principal_b"' in program
    assert 'mode == "recovery"' in program
    assert 'CREATE TABLE "unexpected"' in program
    assert '"recovery_required"' in program
    assert 'session, "aipcs_service_materialise", materialise' in program
    assert 'recovery_state="recovery_required"' in program
    assert "assert_redacted(payload)" in program


def test_embedded_catalog_client_is_syntactically_valid(verifier) -> None:
    program = verifier._catalog_smoke_program()
    compile(program, "installed_catalog_smoke.py", "exec")
    assert "aipcs_mcp.storage.sqlite.service_store" in program
    assert 'mode == "heavy"' in program
    assert 'substituted.status == "incompatible"' in program
    assert "site.getsitepackages()" in program


@pytest.mark.requires_sqlite
def test_embedded_catalog_client_exercises_the_source_contract(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    root = tmp_path / "catalog-root"
    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    monkeypatch.setattr(sys, "argv", ["installed_catalog_smoke.py", str(root), "heavy"])
    exec(compile(verifier._catalog_smoke_program(), "installed_catalog_smoke.py", "exec"), {})
    assert (root / "service-stores").is_dir()
    monkeypatch.setattr(sys, "argv", ["installed_catalog_smoke.py", str(root), "restart"])
    with pytest.raises(SystemExit) as restarted:
        exec(compile(verifier._catalog_smoke_program(), "installed_catalog_smoke.py", "exec"), {})
    assert restarted.value.code == 0


@pytest.mark.requires_sqlite
def test_embedded_domain_schema_client_exercises_the_source_contract(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    program = verifier._domain_schema_smoke_program()
    compile(program, "installed_domain_schema_smoke.py", "exec")
    assert "SQLiteDomainSchemaStore" in program
    assert 'catalog.migrate(locator).status == "ready"' in program
    assert "classify_transition" in program
    assert "store.evolve(locator, transition)" in program
    assert 'source_specification) == DomainSchemaState("incompatible")' in program
    assert "PRAGMA writable_schema=ON" in program
    assert 'ordered == ("title", "quantity")' in program
    assert 'catalog.inspect_migration(locator).status == "ready"' in program
    assert "before_retry = schema_snapshot()" in program
    assert "site.getsitepackages()" in program

    root = tmp_path / "domain-schema-root"
    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    monkeypatch.setattr(
        sys, "argv", ["installed_domain_schema_smoke.py", str(root), "initial"]
    )
    exec(compile(program, "installed_domain_schema_smoke.py", "exec"), {})
    monkeypatch.setattr(
        sys, "argv", ["installed_domain_schema_smoke.py", str(root), "restart"]
    )
    exec(compile(program, "installed_domain_schema_smoke.py", "exec"), {})
    assert (root / "service-stores").is_dir()


def test_embedded_relational_client_exercises_the_source_contract(
    monkeypatch, verifier
) -> None:
    program = verifier._relational_contract_smoke_program()
    compile(program, "installed_relational_contract_smoke.py", "exec")
    assert "aipcs_mcp.relational" in program
    assert "DomainSchemaStore" in program
    assert "site.getsitepackages()" in program

    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    exec(compile(program, "installed_relational_contract_smoke.py", "exec"), {})


def test_embedded_lifecycle_client_exercises_the_source_contract(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    program = verifier._lifecycle_contract_smoke_program()
    compile(program, "installed_lifecycle_contract_smoke.py", "exec")
    assert "aipcs_mcp.lifecycle" in program
    assert "49f31d4f8ae992243644fc2aa7bcb8eadabeb03c74040dae4d1b7b96bd679839" in program
    assert "b22745fa5b9825dba2cca535c649931cda60da46f160d468814269d7ad9bad56" in program
    assert "ManifestV2.model_construct" in program
    assert "FoundationObservation.UNAVAILABLE" in program
    assert "LifecycleResultCategory.OPERATION_IN_PROGRESS" in program
    assert "lifecycle_result_retryable(category) is retryable" in program
    assert "for phase, foundation, target in product(" in program
    assert "for phase, foundation, target, source in product(" in program
    assert "assert materialise_valid_count == 15" in program
    assert "assert evolve_valid_count == 22" in program
    assert "assert result.result_category is category" in program
    assert "tuple(cwd.iterdir()) == before" in program

    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    monkeypatch.setattr(sqlite3, "connect", sqlite3.connect)
    monkeypatch.chdir(tmp_path)
    exec(compile(program, "installed_lifecycle_contract_smoke.py", "exec"), {})
    assert tuple(tmp_path.iterdir()) == ()


@pytest.mark.requires_sqlite
def test_embedded_lifecycle_coordinator_client_exercises_the_source_contract(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    program = verifier._lifecycle_coordinator_smoke_program()
    compile(program, "installed_lifecycle_coordinator_smoke.py", "exec")
    assert "lifecycle_coordinator_module" in program
    assert "data_application_module" in program
    assert "data_requests_module" in program
    assert "data_results_module" in program
    assert "data_store_module" in program
    assert "mcp_server_module" in program
    assert "records_module" in program
    assert "runtime_module" in program
    assert "sqlite_data_store_module" in program
    assert "discovery_module" in program
    assert "domain_schema_module" in program
    assert "topology_module" in program
    assert "LifecycleCoordinator" in program
    assert "PreparedLifecycleClaim" in program
    assert "adopt-materialise" in program
    assert "restart-evolve" in program
    assert "recovery-materialise" in program
    assert 'CREATE TABLE "unexpected"' in program
    assert '"recovery_required"' in program
    assert "PRAGMA journal_mode" in program
    assert "aipcs_registry_claim" in program
    assert "aipcs_registry_identity" in program
    assert "aipcs_registry_receipt" in program
    assert 'MigrationState("registry", 4, 4, "ready")' in program
    assert (
        'tuple(tool.name for tool in mcp_server_module._tools(True, True, True))'
        in program
    )
    assert "aipcs_service_design" in program
    assert "aipcs_service_materialise" in program
    assert "aipcs_service_evolve" in program
    assert "aipcs_record_create" in program
    assert "aipcs_service_summary" in program
    assert "aipcs_branch_assign_records" in program
    assert "aipcs_maintenance_scan" in program

    root = tmp_path / "lifecycle-coordinator-root"
    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    monkeypatch.setattr(
        sys, "argv", ["installed_lifecycle_coordinator_smoke.py", str(root), "initial"]
    )
    exec(compile(program, "installed_lifecycle_coordinator_smoke.py", "exec"), {})
    monkeypatch.setattr(
        sys, "argv", ["installed_lifecycle_coordinator_smoke.py", str(root), "restart"]
    )
    exec(compile(program, "installed_lifecycle_coordinator_smoke.py", "exec"), {})
    assert (root / "registry.sqlite").is_file()


@pytest.mark.requires_sqlite
def test_embedded_portable_lifecycle_client_uses_private_streams_and_restarts(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    program = verifier._portable_lifecycle_smoke_program()
    compile(program, "installed_portable_lifecycle_smoke.py", "exec")
    assert "BytesIO" in program
    assert "PortableCoordinator" in program
    assert "ImportBundleRequest" in program
    assert "MALFORMED_INPUT" in program
    assert "PurgeAuthorityKind.EXPLICIT_OVERRIDE" in program
    assert 'assert mode in {"initial", "restart"}' in program
    assert "AIPCS_RELEASE_POSTGRES_DSN" in program
    assert "postgresql://" not in program
    assert "write_bytes" not in program
    assert "write_text" not in program

    root = tmp_path / "portable-lifecycle-root"
    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    for mode in ("initial", "restart"):
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "installed_portable_lifecycle_smoke.py",
                str(root),
                "installed-source-contract",
                "sqlite",
                "sqlite",
                mode,
            ],
        )
        exec(compile(program, "installed_portable_lifecycle_smoke.py", "exec"), {})
    assert (root / "source" / "registry.sqlite").is_file()
    assert (root / "destination" / "registry.sqlite").is_file()
    assert tuple((root / "destination" / "services").glob("*.sqlite")) == ()


def test_embedded_admin_cli_client_covers_the_installed_v1_11_surface(verifier) -> None:
    program = verifier._admin_cli_smoke_program()
    compile(program, "installed_admin_cli_smoke.py", "exec")
    for command in (
        '"status"',
        '"doctor"',
        '"storage"',
        '"service"',
        '"export"',
        '"import"',
        '"maintenance"',
    ):
        assert command in program
    assert '"--dry-run"' in program
    assert '"--confirm-service-id"' in program
    assert '"verified_receipt"' in program
    assert '"already_exists"' in program
    assert '"validation_failed"' in program
    assert "ADMIN_CLI_OK" in program
    assert "postgresql://" not in program
    assert "AIPCS_RELEASE_POSTGRES_DSN" not in program


def test_embedded_uvx_client_is_isolated_and_runs_a_sqlite_workflow(verifier) -> None:
    program = verifier._uvx_smoke_program()
    compile(program, "uvx_smoke.py", "exec")
    assert '"--isolated"' in program
    assert '"--python", python_text' in program
    assert '"--offline"' not in program
    assert '"aipcs_service_seed"' in program
    assert '"aipcs_service_list"' in program
    assert '"status"' in program
    assert '"service", "list"' in program
    assert "UVX_SMOKE_OK" in program
    assert "postgresql://" not in program


@pytest.mark.requires_sqlite
def test_embedded_registry_r2_client_exercises_the_source_contract(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    program = verifier._registry_r2_smoke_program()
    compile(program, "installed_registry_r2_smoke.py", "exec")
    assert "SQLiteRegistryAdapter" in program
    assert "d40691d8ae8e09b10767b262ac716bc1689c52f4887770d9f43cd84679d291bc" in program
    assert 'MigrationState("registry", 1, 4, "incompatible")' in program
    assert 'MigrationState("registry", 4, 4, "ready")' in program
    assert 'PRAGMA journal_mode' in program
    assert "CompletedNonLifecycleClaim" in program
    assert "(1000, 2, 1001)" in program
    assert "prove_under_cap_retention(999)" in program
    assert "prove_under_cap_retention(1000)" in program
    assert "LifecyclePhase.PREPARED.value" in program
    assert "LifecyclePhase.COMPLETED.value" in program
    assert "LifecyclePhase.RECOVERY_REQUIRED.value" in program
    assert "aipcs_registry_claim" in program
    assert "aipcs_registry_identity" in program
    assert "aipcs_registry_receipt" in program
    assert "R4.migration_id" in program
    assert "invalid lifecycle kind/phase/evidence row was accepted" in program
    assert 'prove_corruption_fails_closed(\n    "checksum"' in program
    assert 'prove_corruption_fails_closed(\n    "schema"' in program
    assert "site.getsitepackages()" in program
    assert "corrupt_database.read_bytes() == corrupt_before" in program

    monkeypatch.setattr("site.getsitepackages", lambda: [str(ROOT / "src")])
    monkeypatch.chdir(tmp_path)
    exec(compile(program, "installed_registry_r2_smoke.py", "exec"), {})
    assert (tmp_path / "registry-root" / "registry.sqlite").is_file()
    assert (tmp_path / "retention-999-root" / "registry.sqlite").is_file()
    assert (tmp_path / "retention-1000-root" / "registry.sqlite").is_file()
    assert (tmp_path / "corrupt-row-root" / "registry.sqlite").is_file()
    assert (tmp_path / "corrupt-checksum-root" / "registry.sqlite").is_file()
    assert (tmp_path / "corrupt-schema-root" / "registry.sqlite").is_file()


def test_catalog_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    verifier.run_installed_catalog_smoke(
        tmp_path / "wheel-venv" / "bin" / "python",
        tmp_path,
        "wheel",
        heavy=True,
        environment={},
        redaction_roots=(),
    )
    verifier.run_installed_catalog_smoke(
        tmp_path / "sdist-venv" / "bin" / "python",
        tmp_path,
        "sdist",
        heavy=False,
        environment={},
        redaction_roots=(),
    )
    assert [label for label, _, _ in calls] == [
        "installed wheel catalog smoke",
        "installed wheel catalog restart",
        "installed sdist catalog smoke",
        "installed sdist catalog restart",
    ]
    assert calls[0][1][0].endswith("wheel-venv/bin/python")
    assert calls[1][1][0].endswith("wheel-venv/bin/python")
    assert calls[2][1][0].endswith("sdist-venv/bin/python")
    assert calls[3][1][0].endswith("sdist-venv/bin/python")
    assert all(call[1][1] == "-I" for call in calls)
    assert calls[0][1][-1] == "heavy"
    assert calls[1][1][-1] == "restart"
    assert calls[2][1][-1] == "baseline"
    assert calls[3][1][-1] == "restart"
    assert calls[0][2] == tmp_path / "wheel-catalog-cwd"
    assert calls[1][2] == tmp_path / "wheel-catalog-cwd"
    assert calls[2][2] == tmp_path / "sdist-catalog-cwd"
    assert calls[3][2] == tmp_path / "sdist-catalog-cwd"
    assert calls[0][2] != calls[2][2]


def test_domain_schema_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_domain_schema_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel domain schema initial",
        "installed wheel domain schema restart",
        "installed sdist domain schema initial",
        "installed sdist domain schema restart",
    ]
    assert calls[0][1][0].endswith("wheel-venv/bin/python")
    assert calls[1][1][0].endswith("wheel-venv/bin/python")
    assert calls[2][1][0].endswith("sdist-venv/bin/python")
    assert calls[3][1][0].endswith("sdist-venv/bin/python")
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][1][-1] == "initial"
    assert calls[1][1][-1] == "restart"
    assert calls[2][1][-1] == "initial"
    assert calls[3][1][-1] == "restart"
    assert calls[0][2] == tmp_path / "wheel-domain-schema-cwd"
    assert calls[1][2] == tmp_path / "wheel-domain-schema-cwd"
    assert calls[2][2] == tmp_path / "sdist-domain-schema-cwd"
    assert calls[3][2] == tmp_path / "sdist-domain-schema-cwd"
    assert calls[0][2] != calls[2][2]
    assert calls[0][1][-2] == calls[1][1][-2]
    assert calls[2][1][-2] == calls[3][1][-2]
    assert calls[0][1][-2] != calls[2][1][-2]


def test_sdist_startup_smoke_runs_stateless_client(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[object, ...]]] = []

    def fake_client(*args, **kwargs):
        calls.append((str(args[5]), args))

    executable = tmp_path / "sdist-venv" / "bin" / "aipcs"
    executable.parent.mkdir(parents=True)
    executable.touch()
    monkeypatch.setattr(verifier, "_run_smoke_client", fake_client)

    verifier.run_sdist_startup_smoke(
        tmp_path / "sdist-venv" / "bin" / "python",
        tmp_path,
        environment={},
        redaction_roots=(),
    )

    assert [mode for mode, _ in calls] == ["stateless"]
    assert calls[0][1][3] == tmp_path / "stateless-root"


def test_public_lifecycle_smoke_runs_restart_and_isolation_for_each_artifact(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[object, ...]]] = []

    def fake_client(*args, **kwargs):
        calls.append((str(args[5]), args))

    monkeypatch.setattr(verifier, "_run_smoke_client", fake_client)
    for name in ("wheel", "sdist"):
        executable = tmp_path / f"{name}-venv" / "bin" / "aipcs"
        executable.parent.mkdir(parents=True)
        executable.touch()
        verifier.run_installed_public_lifecycle_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [mode for mode, _ in calls] == [
        "principal_a",
        "principal_a",
        "principal_b",
        "recovery",
        "principal_a",
        "principal_a",
        "principal_b",
        "recovery",
    ]
    assert calls[0][1][3] == tmp_path / "wheel-public-lifecycle-root"
    assert calls[4][1][3] == tmp_path / "sdist-public-lifecycle-root"
    assert calls[0][1][4] == calls[1][1][4] == "release-principal-wheel-a"
    assert calls[2][1][4] == "release-principal-wheel-b"
    assert calls[3][1][4] == "release-principal-wheel-a"
    assert calls[4][1][4] == calls[5][1][4] == "release-principal-sdist-a"
    assert calls[6][1][4] == "release-principal-sdist-b"
    assert calls[7][1][4] == "release-principal-sdist-a"


def test_relational_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_relational_contract_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel relational contract smoke",
        "installed sdist relational contract smoke",
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][2] == tmp_path / "wheel-relational-contract-cwd"
    assert calls[1][2] == tmp_path / "sdist-relational-contract-cwd"
    assert calls[0][2] != calls[1][2]


def test_lifecycle_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_lifecycle_contract_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel lifecycle contract smoke",
        "installed sdist lifecycle contract smoke",
    ]
    assert calls[0][1][0].endswith("wheel-venv/bin/python")
    assert calls[1][1][0].endswith("sdist-venv/bin/python")
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][2] == tmp_path / "wheel-lifecycle-contract-cwd"
    assert calls[1][2] == tmp_path / "sdist-lifecycle-contract-cwd"
    assert calls[0][2] != calls[1][2]


def test_registry_r2_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_registry_r2_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel registry R2 smoke",
        "installed sdist registry R2 smoke",
    ]
    assert calls[0][1][0].endswith("wheel-venv/bin/python")
    assert calls[1][1][0].endswith("sdist-venv/bin/python")
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][2] == tmp_path / "wheel-registry-r2-cwd"
    assert calls[1][2] == tmp_path / "sdist-registry-r2-cwd"
    assert calls[0][2] != calls[1][2]


def test_wal_release_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_wal_release_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python", tmp_path, name,
            environment={}, redaction_roots=(),
        )
    assert [label for label, _, _ in calls] == [
        "installed wheel WAL release smoke", "installed sdist WAL release smoke"
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][2] == tmp_path / "wheel-wal-release-cwd"
    assert calls[1][2] == tmp_path / "sdist-wal-release-cwd"
    program = verifier._wal_release_smoke_program()
    compile(program, "installed_wal_release_smoke.py", "exec")
    assert "sqlite_version_info >= (3, 51, 3)" in program
    assert "LOCK_HELD" in program and "COMMIT_RETURNED" in program
    assert "contender.mutations.resolve_non_lifecycle" in program
    assert "frozen_service(mode)" in program
    assert "frozen_registry(mode)" in program
    assert "prepared-delete" in program and "prepared-wal" in program
    assert '"byte-preserved"' in program
    assert 'MigrationState("registry", 4, 4, "ready")' in program
    assert '"registry-0004-portable-lifecycle"' in program
    assert "2647ae605b191187bfee7057959699ea2d993a4f9450ada9c02fa191c7395300" in program
    assert 'MigrationState("service_store", 3, 3, "ready")' in program
    assert '"service-store-0003-record-topology"' in program
    assert "8181f28aa6e4f8812ae169ea9754eb13fbfe10b574a88a36968564a4595896d7" in program
    assert "__FROZEN_R2_DDL__" not in program
    assert "from aipcs_mcp.storage.sqlite.migrations import R2" not in program
    assert verifier._FROZEN_R2_DDL
    assert verifier.hashlib.sha256("\n".join(verifier._FROZEN_R2_DDL).encode()).hexdigest() == (
        verifier._FROZEN_R2_CHECKSUM
    )


def test_lifecycle_coordinator_smoke_uses_each_installed_interpreter_and_external_cwd(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_lifecycle_coordinator_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel lifecycle coordinator initial",
        "installed wheel lifecycle coordinator restart",
        "installed sdist lifecycle coordinator initial",
        "installed sdist lifecycle coordinator restart",
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][2] == tmp_path / "wheel-lifecycle-coordinator-cwd"
    assert calls[1][2] == tmp_path / "wheel-lifecycle-coordinator-cwd"
    assert calls[2][2] == tmp_path / "sdist-lifecycle-coordinator-cwd"
    assert calls[3][2] == tmp_path / "sdist-lifecycle-coordinator-cwd"
    assert calls[0][2] != calls[2][2]
    assert calls[0][1][-1] == "initial"
    assert calls[1][1][-1] == "restart"
    assert calls[2][1][-1] == "initial"
    assert calls[3][1][-1] == "restart"
    assert calls[0][1][-2] == calls[1][1][-2]
    assert calls[2][1][-2] == calls[3][1][-2]
    assert calls[0][1][-2] != calls[2][1][-2]


def test_portable_lifecycle_smoke_uses_installed_interpreter_streams_and_restart(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        verifier.run_installed_portable_lifecycle_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel portable lifecycle initial",
        "installed wheel portable lifecycle restart",
        "installed sdist portable lifecycle initial",
        "installed sdist portable lifecycle restart",
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][1][-3:] == ("sqlite", "sqlite", "initial")
    assert calls[1][1][-3:] == ("sqlite", "sqlite", "restart")
    assert calls[2][1][-3:] == ("sqlite", "sqlite", "initial")
    assert calls[3][1][-3:] == ("sqlite", "sqlite", "restart")
    assert calls[0][2] == tmp_path / "wheel-portable-lifecycle-cwd"
    assert calls[2][2] == tmp_path / "sdist-portable-lifecycle-cwd"
    assert calls[0][2] != calls[2][2]


def test_admin_cli_smoke_uses_the_installed_console_command(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name in ("wheel", "sdist"):
        executable = tmp_path / f"{name}-venv" / "bin" / "aipcs"
        executable.parent.mkdir(parents=True)
        executable.touch()
        verifier.run_installed_admin_cli_smoke(
            executable.parent / "python",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "installed wheel administration CLI",
        "installed sdist administration CLI",
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert calls[0][1][3] == str(tmp_path / "wheel-venv" / "bin" / "aipcs")
    assert calls[1][1][3] == str(tmp_path / "sdist-venv" / "bin" / "aipcs")
    assert calls[0][2] == tmp_path / "wheel-admin-cli"
    assert calls[1][2] == tmp_path / "sdist-admin-cli"


def test_uvx_smoke_runs_each_artifact_from_an_isolated_empty_directory(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    for name, suffix in (("wheel", ".whl"), ("sdist", ".tar.gz")):
        verifier.run_uvx_smoke(
            tmp_path / f"{name}-venv" / "bin" / "python",
            "/synthetic/bin/uvx",
            tmp_path / f"aipcs_mcp-0.0.0.dev0{suffix}",
            tmp_path,
            name,
            environment={},
            redaction_roots=(),
        )

    assert [label for label, _, _ in calls] == [
        "isolated uvx wheel",
        "isolated uvx sdist",
    ]
    assert all(args[1] == "-I" for _, args, _ in calls)
    assert all(args[3] == "/synthetic/bin/uvx" for _, args, _ in calls)
    assert calls[0][1][4] == str(tmp_path / "wheel-venv" / "bin" / "python")
    assert calls[1][1][4] == str(tmp_path / "sdist-venv" / "bin" / "python")
    assert calls[0][2] == tmp_path / "wheel-uvx"
    assert calls[1][2] == tmp_path / "sdist-uvx"


def test_postgresql_portable_lifecycle_smoke_covers_both_cross_backend_directions(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path, dict[str, str]]] = []

    def fake_stage(label, args, *, cwd, environment, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd, dict(environment)))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    target = verifier.PostgreSQLReleaseTarget(
        "127.0.0.1",
        5432,
        "installed_fixture",
        "installed_runtime",
        "synthetic-secret",
    )
    verifier.run_postgresql_portable_lifecycle_smoke(
        tmp_path / "wheel-venv" / "bin" / "python",
        tmp_path,
        "wheel",
        target,
        environment={},
        redaction_roots=(),
    )

    assert [label for label, _, _, _ in calls] == [
        "installed PostgreSQL wheel sqlite to postgresql initial",
        "installed PostgreSQL wheel sqlite to postgresql restart",
        "installed PostgreSQL wheel postgresql to sqlite initial",
        "installed PostgreSQL wheel postgresql to sqlite restart",
    ]
    assert [args[-3:] for _, args, _, _ in calls] == [
        ("sqlite", "postgresql", "initial"),
        ("sqlite", "postgresql", "restart"),
        ("postgresql", "sqlite", "initial"),
        ("postgresql", "sqlite", "restart"),
    ]
    assert all(args[1] == "-I" for _, args, _, _ in calls)
    assert all(
        environment[verifier.POSTGRES_RELEASE_DSN_ENV] == target.dsn
        for _, _, _, environment in calls
    )
    assert all(target.dsn not in " ".join(args) for _, args, _, _ in calls)
    assert all(
        cwd == tmp_path / "postgres-wheel-portable-lifecycle-cwd"
        for _, _, cwd, _ in calls
    )


def test_postgresql_admin_cli_smoke_passes_dsn_only_through_the_environment(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path, dict[str, str]]] = []

    def fake_stage(label, args, *, cwd, environment, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd, dict(environment)))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    target = verifier.PostgreSQLReleaseTarget(
        "127.0.0.1",
        5432,
        "installed_fixture",
        "installed_runtime",
        "synthetic-secret",
    )
    python = tmp_path / "wheel-venv" / "bin" / "python"
    executable = python.parent / "aipcs"
    verifier.run_postgresql_admin_cli_smoke(
        python,
        tmp_path,
        executable,
        "release_wheel",
        target,
        name="wheel",
        environment={"KEEP": "yes"},
        redaction_roots=(),
    )

    assert len(calls) == 1
    label, args, cwd, environment = calls[0]
    assert label == "installed PostgreSQL wheel administration CLI"
    assert args[1] == "-I"
    assert args[3:5] == (str(executable), "release_wheel")
    assert cwd == tmp_path / "postgres-wheel-admin-cli"
    assert environment["KEEP"] == "yes"
    assert environment[verifier.POSTGRES_RELEASE_DSN_ENV] == target.dsn
    assert target.dsn not in " ".join(args)


def test_main_hides_unexpected_exception_details(monkeypatch, capsys, verifier) -> None:
    def unexpected(**_: object) -> None:
        raise RuntimeError("private source path and stack detail")

    monkeypatch.setattr(verifier, "verify_release", unexpected)
    assert verifier.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "release verification failed: unexpected internal failure.\n"


def test_main_forwards_exact_tip_and_failed_workspace_choice(
    monkeypatch, verifier
) -> None:
    calls: list[dict[str, bool]] = []

    def capture(**options: bool) -> None:
        calls.append(options)

    monkeypatch.setattr(verifier, "verify_release", capture)
    assert verifier.main(["--exact-tip", "--keep-failed-workdir"]) == 0
    assert calls == [{"keep_failed_workdir": True, "exact_tip": True}]


def test_copy_side_gates_are_direct_and_never_reinvoke_verifier(
    monkeypatch, tmp_path: Path, verifier
) -> None:
    calls: list[tuple[str, tuple[str, ...], Path]] = []

    def fake_stage(label, args, *, cwd, **kwargs):
        calls.append((label, tuple(map(str, args)), cwd))
        return verifier.StageResult(label)

    monkeypatch.setattr(verifier, "run_stage", fake_stage)
    verifier.run_source_gates(
        tmp_path,
        uv="uv",
        environment={},
        redaction_roots=(),
    )
    assert calls
    assert all("verify_release.py" not in arguments for _, arguments, _ in calls)
    assert all(cwd == tmp_path for _, _, cwd in calls)
    assert "git diff --cached --check" in [label for label, _, _ in calls]
    sync_call = next(arguments for label, arguments, _ in calls if label == "source environment")
    boundary_call = next(
        arguments for label, arguments, _ in calls if label == "application boundaries"
    )
    pytest_call = next(arguments for label, arguments, _ in calls if label == "pytest")
    ruff_call = next(arguments for label, arguments, _ in calls if label == "ruff")
    group_index = sync_call.index("--group")
    assert sync_call[group_index : group_index + 2] == ("--group", "dev")
    python_index = sync_call.index("--python")
    assert sync_call[python_index : python_index + 2] == ("--python", str(verifier.sys.executable))
    assert sync_call[-1] == "--no-install-project"
    assert boundary_call[-2:] == ("python", "scripts/check_application_boundaries.py")
    assert "--no-sync" in boundary_call
    assert "--no-sync" in pytest_call
    assert "--no-sync" in ruff_call
    assert pytest_call[-2:] == ("-p", "no:cacheprovider")
    assert ruff_call[-1] == "--no-cache"


def test_checkout_allows_only_the_public_marketplace(verifier, tmp_path: Path) -> None:
    agents = tmp_path / ".agents"
    plugins = agents / "plugins"
    index = plugins / "marketplace.json"
    plugins.mkdir(parents=True)
    index.write_text("{}", encoding="utf-8")
    assert not verifier.generated_checkout_artifacts(tmp_path)
    for extra in (agents / "settings", plugins / "private.json"):
        extra.touch()
        assert agents in verifier.generated_checkout_artifacts(tmp_path)
        extra.unlink()
    index.unlink()
    index.symlink_to(tmp_path / "elsewhere")
    assert agents in verifier.generated_checkout_artifacts(tmp_path)
