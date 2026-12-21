from pathlib import Path
from typing import Literal

import pytest
from harness.builders import make_host_darwin, make_session_darwin, make_spec_darwin

from launcher.lib.git_state import GitState
from launcher.lib.host_state import DeclaredDir
from launcher.lib.launch_config.darwin.compute import compute_launch_config
from launcher.lib.symlinks import ResolvedPath


def _env() -> dict[str, str]:
    session = make_session_darwin()
    config = compute_launch_config(make_spec_darwin(), make_host_darwin(), session)
    pairs = [arg.split("=", 1) for arg in config.argv_before_env if "=" in arg]
    return {name: value for name, value in pairs}


def test_home_and_tmpdir_live_in_the_session_directory() -> None:
    session = make_session_darwin()

    env = _env()

    assert env["HOME"] == str(session.sandbox_home)
    assert env["TMPDIR"] == str(session.sandbox_tmpdir)


def test_claude_code_tmpdir_follows_tmpdir() -> None:
    env = _env()

    assert env["CLAUDE_CODE_TMPDIR"] == env["TMPDIR"]


def test_java_is_pointed_at_the_proxy_and_the_truststore() -> None:
    truststore = Path(
        "/sessions/20260101-000000-1-sandboxed-agent/tmp/java-truststore.p12"
    )
    session = make_session_darwin(proxy_port=12345, java_truststore=truststore)

    config = compute_launch_config(make_spec_darwin(), make_host_darwin(), session)

    assert dict(entry.split("=", 1) for entry in config.append_env) == {
        "MAVEN_ARGS": "-Daether.connector.http.useSystemProperties=true "
        "-Daether.transport.apache.useSystemProperties=true",
        "JAVA_TOOL_OPTIONS": f'-Djavax.net.ssl.trustStore="{truststore}" '
        "-Djavax.net.ssl.trustStoreType=PKCS12 "
        "-Djavax.net.ssl.trustStorePassword=changeit "
        "-Dhttp.proxyHost=127.0.0.1 -Dhttp.proxyPort=12345 "
        "-Dhttps.proxyHost=127.0.0.1 -Dhttps.proxyPort=12345 "
        '-Duser.home="/sessions/20260101-000000-1-sandboxed-agent/home"',
    }


def test_java_uses_ipv4_sockets_in_open_mode() -> None:
    config = compute_launch_config(
        make_spec_darwin(), make_host_darwin(), make_session_darwin()
    )

    assert config.append_env == ("JAVA_TOOL_OPTIONS=-Djava.net.preferIPv4Stack=true",)


def test_java_is_left_alone_without_a_truststore() -> None:
    session = make_session_darwin(proxy_port=12345)

    config = compute_launch_config(make_spec_darwin(), make_host_darwin(), session)

    assert config.append_env == ()


def _profile(workspace_dir: Path = Path("/home/someone/project")) -> list[str]:
    config = compute_launch_config(
        make_spec_darwin(),
        make_host_darwin(workspace_dir=workspace_dir),
        make_session_darwin(),
    )
    return list(config.seatbelt_profile_lines)


def test_the_data_volume_deny_follows_the_system_allow() -> None:
    lines = _profile()

    allow = lines.index('  (subpath "/System"))')
    deny = lines.index('(deny file-read* (subpath "/System/Volumes"))')
    assert allow < deny


def test_library_preferences_is_never_granted() -> None:
    assert not any("/Library/Preferences" in line for line in _profile())


def test_process_snooping_sysctls_are_denied_after_the_allow() -> None:
    lines = _profile()

    allow = lines.index("(allow sysctl-read)")
    assert lines[allow + 2 : allow + 7] == [
        "(deny sysctl-read",
        '  (sysctl-name-prefix "kern.procargs")',
        '  (sysctl-name-regex #"^kern\\.proc\\."))',
        "(deny process-info*)",
        "(allow process-info* (target same-sandbox))",
    ]


def test_ancestors_between_home_and_workspace_are_stat_only() -> None:
    lines = _profile(Path("/home/someone/a/b/c/d/e"))

    for ancestor in ("a", "a/b", "a/b/c", "a/b/c/d"):
        assert (
            f'(allow file-read-metadata (literal "/home/someone/{ancestor}"))' in lines
        )


def test_git_discovery_is_stat_only_on_the_workspace_ancestors() -> None:
    store_target = Path("/nix/store/aaa-foo/share/thing")
    host = make_host_darwin(
        workspace_dir=Path("/home/someone/a/b/project"),
        declared=(_declared_dir(Path("/home/someone/.cache/uv"), "ro", store_target),),
    )

    config = compute_launch_config(make_spec_darwin(), host, make_session_darwin())
    lines = list(config.seatbelt_profile_lines)

    assert f'(allow file-read* (subpath "{store_target}"))' in lines
    assert [line for line in lines if '.git"' in line] == [
        f'(allow file-read-metadata (literal "{directory}"))'
        for directory in (
            "/home/someone/a/b/.git",
            "/home/someone/a/.git",
            "/home/someone/.git",
            "/home/.git",
            "/.git",
        )
    ]


def test_nothing_under_usr_bin_is_executable_but_env() -> None:
    exec_lines = [line for line in _profile() if line.startswith("(allow process-exec")]

    assert [line for line in exec_lines if "/usr/bin" in line] == [
        '(allow process-exec (literal "/usr/bin/env"))'
    ]


def test_git_is_told_never_to_invent_an_identity() -> None:
    env = _env()

    assert (
        env["GIT_CONFIG_COUNT"],
        env["GIT_CONFIG_KEY_0"],
        env["GIT_CONFIG_VALUE_0"],
    ) == (
        "1",
        "user.useConfigOnly",
        "true",
    )


def test_allow_nix_grants_the_store_and_the_daemon_socket_only_with_a_socket() -> None:
    socket = Path("/nix/var/nix/daemon-socket/socket")
    closure = (Path("/nix/store/aaa-coreutils"),)

    with_nix = compute_launch_config(
        make_spec_darwin(allow_nix=True, allow_unix_sockets=True),
        make_host_darwin(nix_daemon_socket=socket, closure_paths=closure),
        make_session_darwin(),
    ).seatbelt_profile_lines
    without_nix = compute_launch_config(
        make_spec_darwin(),
        make_host_darwin(closure_paths=closure),
        make_session_darwin(),
    ).seatbelt_profile_lines

    assert '(allow file-read* (subpath "/nix/store"))' in with_nix
    assert f'  (remote unix-socket (path-literal "{socket}")))' in with_nix
    assert '(allow file-read* (subpath "/nix/store"))' not in without_nix
    assert not any("/nix/var" in line for line in without_nix)
    assert '(allow file-read* (subpath "/nix/store/aaa-coreutils"))' in without_nix


def _declared_dir(
    path: Path, mode: Literal["rw", "ro"], link_target: Path
) -> DeclaredDir:
    return DeclaredDir(
        unexpanded_path=str(path),
        expanded_path=path,
        mode=mode,
        exists=True,
        parent_symlinks=(),
        hops=(),
        unfollowed_symlink=None,
        inner_symlinks=(
            ResolvedPath(
                physical_path=path / "link", parent_symlinks=(), hops=(link_target,)
            ),
        ),
    )


@pytest.mark.parametrize("mode", ["rw", "ro"])
def test_a_symlink_within_a_declared_dir_is_not_warned_about(
    mode: Literal["rw", "ro"],
) -> None:
    cache = Path("/home/someone/.cache/uv")
    host = make_host_darwin(
        declared=(_declared_dir(cache, mode, cache / "archive-v0" / "abc"),)
    )

    config = compute_launch_config(make_spec_darwin(), host, make_session_darwin())

    assert config.warnings == ()


def test_a_symlink_within_the_workspace_is_not_warned_about() -> None:
    workspace = Path("/home/someone/project")
    link = ResolvedPath(
        physical_path=workspace / "link",
        parent_symlinks=(),
        hops=(workspace / "src" / "target",),
    )
    host = make_host_darwin(workspace_dir=workspace, workspace_inner_symlinks=(link,))

    config = compute_launch_config(make_spec_darwin(), host, make_session_darwin())

    assert config.warnings == ()


def test_a_symlink_outside_every_grant_is_still_warned_about() -> None:
    cache = Path("/home/someone/.cache/uv")
    outside = Path("/home/someone/secret")
    host = make_host_darwin(declared=(_declared_dir(cache, "rw", outside),))

    config = compute_launch_config(make_spec_darwin(), host, make_session_darwin())

    assert config.warnings == (
        f"[WARN][agent-sandbox.nix] ignoring symlink to {outside}: outside "
        "permitted paths. Declare it as a rwDir, rwFile, roDir or roFile to allow access.",
    )


def test_git_enabled_is_set_only_when_git_is_usable() -> None:
    workspace = Path("/home/someone/project")
    git = GitState(
        common_dir=workspace / ".git",
        repo_root=workspace,
        work_tree_root=workspace,
        protected_dirs=(),
        protected_files={},
        readonly_dirs=(),
    )

    with_git = compute_launch_config(
        make_spec_darwin(), make_host_darwin(git=git), make_session_darwin()
    ).argv_before_env
    without_git = compute_launch_config(
        make_spec_darwin(), make_host_darwin(), make_session_darwin()
    ).argv_before_env

    assert "AGENT_SANDBOX_GIT_ENABLED=1" in with_git
    assert not any(arg.startswith("AGENT_SANDBOX_GIT_ENABLED=") for arg in without_git)
