import os
import socket
from dataclasses import replace
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.builders import make_spec_darwin, make_spec_linux
from launcher import prepare
from launcher.lib import host_state
from launcher.lib.constants import INFO_PREFIX, ISSUES_URL, WARN_PREFIX
from launcher.lib.host_state import (
    _parse_nix_sandbox_setting,
    _parse_nix_user_is_trusted,
    _get_workspace_dir,
    _path_is_socket,
    get_nix_daemon_socket_path,
)

CONFIG_SHOW = "\n".join(
    [
        "allowed-users = *",
        "sandbox = false",
        "sandbox-fallback = false",
        "store = auto",
        "trusted-users = root",
    ]
)


def test_sandbox_setting_is_read_from_a_config_show_listing() -> None:
    assert _parse_nix_sandbox_setting(CONFIG_SHOW) == "false"


def test_every_sandbox_value_nix_accepts_is_recognised() -> None:
    for value in ("true", "false", "relaxed"):
        assert _parse_nix_sandbox_setting(f"sandbox = {value}\n") == value


def test_sandbox_fallback_is_not_mistaken_for_sandbox() -> None:
    assert _parse_nix_sandbox_setting("sandbox-fallback = true\n") is None


def test_unknown_sandbox_value_reads_as_unknown() -> None:
    # Unknown rather than a default, so a future nix value cannot silently
    # become the permissive answer.
    assert _parse_nix_sandbox_setting("sandbox = someday\n") is None


def test_missing_sandbox_line_reads_as_unknown() -> None:
    assert _parse_nix_sandbox_setting("") is None


def test_trusted_is_read_from_store_info() -> None:
    assert _parse_nix_user_is_trusted('{"trusted":true,"url":"daemon"}') is True
    assert _parse_nix_user_is_trusted('{"trusted":false,"url":"daemon"}') is False


def test_trusted_is_read_from_an_older_daemons_integer() -> None:
    assert _parse_nix_user_is_trusted('{"trusted":1}') is True
    assert _parse_nix_user_is_trusted('{"trusted":0}') is False


def test_absent_trusted_field_reads_as_unknown() -> None:
    assert _parse_nix_user_is_trusted('{"url":"daemon","version":"2.18.1"}') is None


def test_unparseable_store_info_reads_as_unknown() -> None:
    assert _parse_nix_user_is_trusted("error: connection refused") is None
    assert _parse_nix_user_is_trusted("[]") is None


def test_daemon_socket_path_honours_the_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    real = Path(os.path.realpath(tmp_path)) / "socket"
    link = tmp_path / "link"
    link.symlink_to(real)
    monkeypatch.setenv("NIX_DAEMON_SOCKET_PATH", str(link))

    assert get_nix_daemon_socket_path() == real


def test_a_missing_path_is_not_a_socket(tmp_path: Path) -> None:
    assert not _path_is_socket(tmp_path / "socket")


def test_a_regular_file_is_not_a_socket(tmp_path: Path) -> None:
    regular = tmp_path / "socket"
    regular.touch()

    assert not _path_is_socket(regular)


def test_a_listening_socket_is_a_socket(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind("socket")

        assert _path_is_socket(tmp_path / "socket")


def test_a_symlinked_workspace_resolves_to_its_physical_path(tmp_path: Path) -> None:
    real = Path(os.path.realpath(tmp_path)) / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)

    assert _get_workspace_dir("$PWD", {"PWD": str(link)}) == real


@pytest.mark.parametrize("declared", ["/nix/store", "/nix", "/"])
def test_a_directory_containing_the_whole_store_is_not_scanned(
    monkeypatch: pytest.MonkeyPatch,
    declared: str,
) -> None:
    import launcher.lib.host_state as host_state

    scanned: list[Path] = []

    def fake_scan(
        directory: Path,
        masked: object,
        max_depth: object,
        *,
        label: object,
        scan_warnings: object = None,
    ) -> tuple[()]:
        scanned.append(directory)
        return ()

    monkeypatch.setattr(host_state, "_get_inner_symlinks", fake_scan)

    paths = host_state._get_declared_paths([declared], "ro", "dir", ())

    assert scanned == []
    assert isinstance(paths[0], host_state.DeclaredDir)
    assert paths[0].inner_symlinks == ()


@pytest.mark.parametrize("declared", ["/nix/store/abc-pkg", "/nix/var"])
def test_a_directory_not_containing_the_whole_store_is_still_scanned(
    monkeypatch: pytest.MonkeyPatch,
    declared: str,
) -> None:
    import launcher.lib.host_state as host_state

    scanned: list[Path] = []

    def fake_scan(
        directory: Path,
        masked: object,
        max_depth: object,
        *,
        label: object,
        scan_warnings: object = None,
    ) -> tuple[()]:
        scanned.append(directory)
        return ()

    monkeypatch.setattr(host_state, "_get_inner_symlinks", fake_scan)

    host_state._get_declared_paths([declared], "ro", "dir", ())

    assert scanned == [Path(declared)]


@pytest.mark.parametrize(
    ("label", "max_depth"),
    [("roDir", None), ("rwDir", None), ("workspaceDir", 1)],
)
@pytest.mark.parametrize("empty", [False, True])
def test_fast_scan_is_silent(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    label: str,
    max_depth: int | None,
    empty: bool,
) -> None:
    directory = Path(os.path.realpath(tmp_path))
    if not empty:
        (directory / "child").mkdir()
        (directory / "target").touch()
        (directory / "link").symlink_to(directory / "target")
    monkeypatch.setattr(host_state, "time", SimpleNamespace(monotonic=lambda: 0.0))
    scan_warnings: list[str] = []

    found = host_state._get_inner_symlinks(
        directory, (), max_depth, label=label, scan_warnings=scan_warnings
    )

    assert [inner.physical_path for inner in found] == (
        [] if empty else [directory / "link"]
    )
    assert scan_warnings == []
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


@pytest.mark.parametrize(
    ("ticks", "empty"),
    [
        ((0.0, 0.0, 3.0, 5.0), False),
        ((0.0, 0.0, 0.0, 0.0, 3.0), False),
        ((0.0, 0.0, 3.0), True),
    ],
)
def test_slow_workspace_scan_reports_once(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    ticks: tuple[float, ...],
    empty: bool,
) -> None:
    directory = Path(os.path.realpath(tmp_path))
    if not empty:
        (directory / "target").touch()
        (directory / "link").symlink_to(directory / "target")
    clock = iter(ticks)
    monkeypatch.setattr(
        host_state, "time", SimpleNamespace(monotonic=lambda: next(clock))
    )
    scan_warnings: list[str] = []

    found = host_state._get_inner_symlinks(
        directory,
        (),
        host_state.WORKSPACE_INNER_SYMLINK_DEPTH,
        label="workspaceDir",
        scan_warnings=scan_warnings,
    )

    assert [inner.physical_path for inner in found] == (
        [] if empty else [directory / "link"]
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    if not empty and ticks[2] >= host_state.INNER_SYMLINK_NOTICE_SECONDS:
        assert captured.err == (
            f"{INFO_PREFIX} scanning {directory} (workspaceDir) for symlinks, "
            f"still running after {host_state.INNER_SYMLINK_NOTICE_SECONDS:g}s\n"
        )
    else:
        assert captured.err == ""
    assert scan_warnings == [
        f"{WARN_PREFIX} scanned {directory} (workspaceDir) for symlinks in "
        f"{ticks[-1]:.0f}s (1 directory); declare a narrower directory to avoid "
        f"this at every launch. If the wide directory is a use-case worth "
        f"supporting, please open an issue: {ISSUES_URL}"
    ]


@pytest.mark.parametrize("platform", ["linux", "darwin"])
@pytest.mark.parametrize("mode", ["rw", "ro"])
def test_slow_scan_warning_follows_summary(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    platform: str,
    mode: str,
) -> None:
    root = Path(os.path.realpath(tmp_path))
    home = root / "home"
    workspace = root / "workspace"
    directory = root / "declared"
    session_dir = root / "session"
    for path in (home, workspace, directory, session_dir):
        path.mkdir()
    (directory / "child").mkdir()
    closure = root / "closure"
    closure.write_text("")
    monkeypatch.chdir(workspace)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PWD", str(workspace))
    ticks = count()
    monkeypatch.setattr(
        host_state, "time", SimpleNamespace(monotonic=lambda: next(ticks) * 5.0)
    )

    if platform == "linux":
        monkeypatch.setattr(host_state, "_read_no_new_privs", lambda: False)
        spec_linux = replace(
            make_spec_linux(),
            workspace_dir=str(workspace),
            closure_paths_file=closure,
            allow_unix_sockets=True,
            rw_dirs=(str(directory),) if mode == "rw" else (),
            ro_dirs=(str(directory),) if mode == "ro" else (),
        )
        assert prepare._prepare_launch_linux(spec_linux, session_dir, {}) == session_dir
    else:
        spec_darwin = replace(
            make_spec_darwin(),
            workspace_dir=str(workspace),
            closure_paths_file=closure,
            rw_dirs=(str(directory),) if mode == "rw" else (),
            ro_dirs=(str(directory),) if mode == "ro" else (),
        )
        assert prepare._prepare_launch_darwin(spec_darwin, session_dir, {}) == session_dir

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count(f"{INFO_PREFIX} scanning") == 2
    assert captured.err.count(f"{WARN_PREFIX} scanned") == 2
    assert captured.err.index(f"{INFO_PREFIX} session:") < captured.err.index(
        f"{WARN_PREFIX} scanned"
    )
    assert f"{directory} ({mode}Dir)" in captured.err
    assert "(2 directories)" in captured.err
    assert f"{workspace} (workspaceDir)" in captured.err
    assert "(1 directory)" in captured.err
    assert "scanned" not in (session_dir / "launch.log").read_text()
