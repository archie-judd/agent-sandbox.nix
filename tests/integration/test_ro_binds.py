import subprocess
import sys
from pathlib import Path

import pytest

from harness.build import BuildSandbox
from harness.launch import Launch
from harness.probes import PathOp, probe_paths

READ_ONLY = {"linux": "EROFS", "darwin": "EPERM"}[sys.platform]
NESTED = ".agent-sandbox-nested-ro"


@pytest.fixture
def ro_sandbox(build_sandbox: BuildSandbox, fake_home: Path) -> Path:
    (fake_home / ".test-ro-dir").mkdir()
    (fake_home / ".test-ro-dir" / "contents.txt").write_text("dir-content\n")
    (fake_home / ".test-ro-file").write_text("file-content\n")
    (fake_home / NESTED / "vendor").mkdir(parents=True)
    (fake_home / NESTED / "vendor" / "contents.txt").write_text("dir-content\n")
    (fake_home / NESTED / "pinned.txt").write_text("file-content\n")
    return build_sandbox("ro-binds-sandbox")


def _assert_untouched(ro_dir: Path, ro_file: Path) -> None:
    assert (ro_dir / "contents.txt").read_text() == "dir-content\n"
    assert ro_file.read_text() == "file-content\n"
    assert sorted(path.name for path in ro_dir.iterdir()) == ["contents.txt"]


def test_ro_paths_are_readable(ro_sandbox: Path, launch: Launch) -> None:
    result = launch(
        ro_sandbox, 'cat "$HOME/.test-ro-dir/contents.txt" "$HOME/.test-ro-file"; ls "$HOME/.test-ro-dir"'
    )

    assert result.stdout == "dir-content\nfile-content\ncontents.txt\n", result.stderr


def test_ro_paths_are_not_writable(ro_sandbox: Path, launch: Launch, fake_home: Path) -> None:
    ro_dir = Path("$HOME/.test-ro-dir")
    checks: list[tuple[PathOp, Path]] = [
        ("write", ro_dir / "contents.txt"),
        ("create", ro_dir / "new-file"),
        ("delete", ro_dir / "contents.txt"),
        ("write", Path("$HOME/.test-ro-file")),
    ]

    outcomes = probe_paths(launch, ro_sandbox, checks)

    assert outcomes == {check: READ_ONLY for check in checks}
    _assert_untouched(fake_home / ".test-ro-dir", fake_home / ".test-ro-file")


def test_a_symlink_within_a_ro_dir_launches_without_a_warning(
    ro_sandbox: Path, launch: Launch, fake_home: Path
) -> None:
    ro_dir = fake_home / ".test-ro-dir"
    (ro_dir / "link").symlink_to(ro_dir / "contents.txt")

    result = launch(ro_sandbox, 'cat "$HOME/.test-ro-dir/link"')

    assert result.returncode == 0, result.stderr
    assert "ignoring symlink" not in result.stderr
    assert result.stdout == "dir-content\n"


def test_ro_paths_nested_in_the_workspace_stay_read_only(
    ro_sandbox: Path, launch: Launch, fake_home: Path
) -> None:
    workspace = fake_home / NESTED
    checks: list[tuple[PathOp, Path]] = [
        ("write", workspace / "vendor" / "contents.txt"),
        ("create", workspace / "vendor" / "new-file"),
        ("delete", workspace / "vendor" / "contents.txt"),
        ("write", workspace / "pinned.txt"),
        ("create", workspace / "sibling-file"),
    ]

    contents = launch(ro_sandbox, "cat vendor/contents.txt pinned.txt; ls vendor", cwd=workspace)
    outcomes = probe_paths(launch, ro_sandbox, checks, cwd=workspace)

    assert contents.stdout == "dir-content\nfile-content\ncontents.txt\n", contents.stderr
    assert outcomes == {
        **{check: READ_ONLY for check in checks},
        ("create", workspace / "sibling-file"): "ok",
    }
    _assert_untouched(workspace / "vendor", workspace / "pinned.txt")


@pytest.fixture
def ro_workspace_sandbox(build_sandbox: BuildSandbox) -> Path:
    return build_sandbox("ro-workspace")


def _git(*args: str) -> None:
    subprocess.run(["git", "-c", "init.defaultBranch=main", *args], check=True, capture_output=True)


def test_a_read_only_workspace_keeps_its_git_dir_read_only(
    ro_workspace_sandbox: Path, launch: Launch, tmp_path: Path
) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    _git("-C", str(workspace), "init", "-q")
    _git("-C", str(workspace), "config", "user.email", "test@test.com")
    _git("-C", str(workspace), "config", "user.name", "Test")
    _git("-C", str(workspace), "commit", "-q", "--allow-empty", "-m", "initial")
    config = (workspace / ".git" / "config").read_text()
    head = (workspace / ".git" / "HEAD").read_text()
    checks: list[tuple[PathOp, Path]] = [
        ("write", workspace / ".git" / "config"),
        ("create", workspace / ".git" / "new-file"),
    ]

    outcomes = probe_paths(launch, ro_workspace_sandbox, checks, cwd=workspace)
    commit = launch(
        ro_workspace_sandbox,
        "git commit --allow-empty -q -m sandbox-commit && echo commit",
        cwd=workspace,
    )

    assert outcomes == {check: READ_ONLY for check in checks}
    assert commit.stdout == "", commit.stderr
    assert (workspace / ".git" / "config").read_text() == config
    assert (workspace / ".git" / "HEAD").read_text() == head
    assert not (workspace / ".git" / "new-file").exists()
