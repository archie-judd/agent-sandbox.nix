import os
import time
from pathlib import Path

import pytest

from harness.build import BuildSandbox
from harness.launch import Launch, launch_background
from launcher.lib.constants import PROXY_PID


def _is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_the_exit_status_reaches_the_caller(basic_sandbox: Path, launch: Launch) -> None:
    assert launch(basic_sandbox, "exit 3").returncode == 3


def test_the_proxy_is_killed_on_exit(
    build_sandbox: BuildSandbox, launch: Launch, sessions_root: Path
) -> None:
    result = launch(build_sandbox("network-allowed"), "true")

    assert result.returncode == 0, result.stderr
    (session,) = sessions_root.iterdir()
    pid = int((session / PROXY_PID).read_text())
    deadline = time.monotonic() + 2
    while _is_running(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not _is_running(pid)


@pytest.mark.darwin
@pytest.mark.parametrize("status", [0, 3])
def test_the_session_home_and_tmpdir_are_removed_on_exit(
    basic_sandbox: Path, launch: Launch, sessions_root: Path, status: int
) -> None:
    result = launch(basic_sandbox, f'printf "%s\\n%s" "$HOME" "$TMPDIR"; exit {status}')

    assert result.returncode == status, result.stderr
    home, tmpdir = (Path(line) for line in result.stdout.splitlines())
    root = Path(os.path.realpath(sessions_root))
    assert (home.parent.parent, home.name) == (root, "home")
    assert (tmpdir.parent.parent, tmpdir.name) == (root, "tmp")
    assert not home.exists()
    assert not tmpdir.exists()


def _declared_env(sessions_root: Path) -> Path | None:
    for session in sessions_root.iterdir():
        path = session / "env" / "declared-env"
        if path.exists():
            return path
    return None


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    return workspace


def test_the_declared_env_file_is_private_while_the_sandbox_runs(
    basic_sandbox: Path, fake_home: Path, sessions_root: Path, workspace: Path
) -> None:
    with launch_background(
        basic_sandbox,
        "sleep 30",
        is_ready=lambda: _declared_env(sessions_root) is not None,
        cwd=workspace,
        home=fake_home,
        sessions_root=sessions_root,
    ):
        declared_env = _declared_env(sessions_root)
        assert declared_env is not None
        assert declared_env.stat().st_mode & 0o777 == 0o600
        assert declared_env.parent.stat().st_mode & 0o777 == 0o700


def test_the_declared_env_file_is_removed_on_exit(
    basic_sandbox: Path, launch: Launch, sessions_root: Path
) -> None:
    result = launch(basic_sandbox, "true")

    assert result.returncode == 0, result.stderr
    (session,) = sessions_root.iterdir()
    assert not (session / "env" / "declared-env").exists()
