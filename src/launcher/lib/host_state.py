"""Reads the host and decides nothing. Every path returned is physical
(parents fully followed, final component left alone), because these paths
become bubblewrap and seatbelt rules and the kernel resolves symlinks before
either is matched, so an unresolved name would match nothing."""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, Sequence, TypedDict, assert_never

from launcher.lib.build_spec import (
    SandboxBuildSpecDarwin,
    SandboxBuildSpecLinux,
)
from launcher.lib.constants import ERROR_PREFIX, INFO_PREFIX, WARN_PREFIX
from launcher.lib.git_state import GitState, _find_work_tree_root, read_git_state
from launcher.lib.symlinks import ResolvedPath, Symlink, resolve_path

SYSTEMD_RESOLV_CONF = Path("/run/systemd/resolve/resolv.conf")
IPV6_SYSCTL_DIR = Path("/proc/sys/net/ipv6")
RESOLV_CONF = Path("/etc/resolv.conf")
DEFAULT_NIX_DAEMON_SOCKET = Path("/nix/var/nix/daemon-socket/socket")
# A wedged daemon would otherwise hang the launch with nothing on screen.
NIX_PROBE_TIMEOUT_SECONDS = 10
WORKSPACE_INNER_SYMLINK_DEPTH = 1


@dataclass(frozen=True, kw_only=True)
class DeclaredPath:
    unexpanded_path: str
    # A relative path is left exactly as expanded: resolving it would pick a
    # base directory, which is the very choice get_launch_refusals refuses
    # it for.
    expanded_path: Path
    mode: Literal["rw", "ro"]
    exists: bool
    parent_symlinks: tuple[Symlink, ...]
    hops: tuple[Path, ...]
    # Why resolution stopped, when it did; None when the path resolved.
    unfollowed_symlink: str | None


@dataclass(frozen=True, kw_only=True)
class DeclaredFile(DeclaredPath):
    pass


@dataclass(frozen=True, kw_only=True)
class DeclaredDir(DeclaredPath):
    inner_symlinks: tuple[ResolvedPath, ...]


@dataclass(frozen=True, kw_only=True)
class MaskedPath:
    unexpanded_path: str
    expanded_path: Path
    kind: Literal["dir", "file"]
    exists: bool
    is_dir: bool
    hops: tuple[Path, ...]
    unfollowed_symlink: str | None
    is_tracked: bool


@dataclass(frozen=True, kw_only=True)
class HostState:
    workspace_dir: Path
    workspace_dir_exists: bool
    wrapper_config_files: tuple[Path, ...]
    workspace_inner_symlinks: tuple[ResolvedPath, ...]
    launch_dir: Path
    real_home: Path
    uid: int
    gid: int
    term: str | None
    has_controlling_terminal: bool
    declared: tuple[DeclaredPath, ...]
    masked: tuple[MaskedPath, ...]
    git: GitState | None
    git_masked: bool
    closure_paths: tuple[Path, ...]
    nix_daemon_socket: Path | None
    # Both describe the host's nix daemon, never the sandbox. None means the
    # host could not be asked.
    nix_sandbox_setting: Literal["true", "false", "relaxed"] | None
    nix_user_is_trusted: bool | None


@dataclass(frozen=True, kw_only=True)
class HostStateLinux(HostState):
    resolv_conf_names_loopback: bool
    systemd_resolv_conf: Path | None
    machine: str
    ipv6_available: bool
    no_new_privs: bool


@dataclass(frozen=True, kw_only=True)
class HostStateDarwin(HostState):
    tty: Path | None


def _path_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _path_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _path_is_socket(path: Path) -> bool:
    try:
        return path.is_socket()
    except OSError:
        return False


def _expand_env_var(reference: str, environ: dict[str, str]) -> str:
    _IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
    if reference.startswith("{"):
        name = reference[1:-1]
    else:
        name = reference
    if not _IDENTIFIER.match(name):
        raise ValueError(f"unsupported expansion '${{{name}}}'")
    value = environ.get(name)
    if value is None:
        raise ValueError(f"${name} is not set in the environment")
    return value


def _expand_path(unexpanded: str, environ: dict[str, str]) -> Path:
    """Expand `$VAR`, `${VAR}` and a leading `~`, and nothing else. There is
    no command substitution, and an undefined variable is fatal rather than
    empty."""
    # The braced alternative is permissive on purpose, so unsupported forms
    # like ${VAR:-default} are refused by name rather than passed through.
    _BASH_VAR_EXPANSION = re.compile(r"\$(\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*)")

    if unexpanded == "~" or unexpanded.startswith("~/"):
        home = environ.get("HOME")
        if not home:
            raise SystemExit(f"{ERROR_PREFIX} {unexpanded}: HOME is not set")
        unexpanded = home + unexpanded[1:]
    elif unexpanded.startswith("~"):
        raise SystemExit(
            f"{ERROR_PREFIX} {unexpanded}: ~user expansion is not supported; "
            f"write the path out or use $HOME"
        )

    parts: list[str] = []
    position = 0
    matches = _BASH_VAR_EXPANSION.finditer(unexpanded)
    try:
        for match in matches:
            literal = unexpanded[position : match.start()]
            reference = match.group(1)
            value = _expand_env_var(reference, environ)
            parts.append(literal)
            parts.append(value)
            position = match.end()
    except ValueError as error:
        raise SystemExit(f"{ERROR_PREFIX} {unexpanded}: {error}") from error
    parts.append(unexpanded[position:])

    expanded = "".join(parts)
    return Path(expanded)


# Not imported from launch_config.shared, which imports this module.
_NIX_STORE = Path("/nix/store")


def _get_symlink_scan_excludes(
    unexpanded: Sequence[str],
) -> tuple[set[str], set[Path]]:
    excluded_names: set[str] = set()
    excluded_paths: set[Path] = set()
    environ = dict(os.environ)
    for entry in unexpanded:
        if "/" not in entry and not entry.startswith(("$", "~")):
            excluded_names.add(entry)
            continue
        expanded = _expand_path(entry, environ)
        if not expanded.is_absolute():
            raise SystemExit(
                f"{ERROR_PREFIX} symlinkScanExcludes {entry}: "
                f"expanded path '{expanded}' must be absolute"
            )
        resolved, unfollowed_symlink = resolve_path(expanded)
        if unfollowed_symlink is not None:
            raise SystemExit(
                f"{ERROR_PREFIX} symlinkScanExcludes {entry}: {unfollowed_symlink}"
            )
        excluded_paths.add(resolved.physical_path)
    return excluded_names, excluded_paths


def _is_scan_excluded(
    directory: Path, symlink_scan_excludes: tuple[set[str], set[Path]] | None
) -> bool:
    if symlink_scan_excludes is None:
        return False
    excluded_names, excluded_paths = symlink_scan_excludes
    return directory.name in excluded_names or directory in excluded_paths


def _get_inner_symlinks(
    directory: Path,
    masked: Sequence[MaskedPath],
    max_depth: int | None,
    symlink_scan_excludes: tuple[set[str], set[Path]] | None = None,
) -> tuple[ResolvedPath, ...]:
    stack = [(directory, 1)]
    seen = set()
    inner_symlinks: list[ResolvedPath] = []
    root_is_physical = os.path.realpath(directory) == str(directory)
    skipped = {str(mask.expanded_path) for mask in masked}
    if _is_scan_excluded(directory, symlink_scan_excludes):
        return ()
    excluded_names, excluded_paths = symlink_scan_excludes or (set(), set())
    excluded_path_strings = {str(path) for path in excluded_paths}

    while stack:
        current, depth = stack.pop()
        try:
            entries = sorted(os.scandir(current), key=lambda entry: entry.name)
        except OSError:
            continue

        for entry in entries:
            if entry.path in skipped:
                continue
            if entry.is_symlink():
                if not os.path.exists(entry.path):
                    continue
                # Resolved from `current` rather than from the root, for
                # speed: the walk only descends through real directories from
                # a physical root, so `current` holds no symlink. The cost is a
                # race the full walk would catch: a directory swapped for a
                # symlink between being listed and being descended into goes
                # unrecorded in parent_symlinks.
                resolved, unfollowed_symlink = resolve_path(
                    Path(entry.path),
                    physical_ancestor=current if root_is_physical else None,
                )
                # Dropped rather than refused: one unfollowable link says nothing
                # about the declared directory, and a partial walk records no
                # landing to expose.
                if unfollowed_symlink is None:
                    inner_symlinks.append(resolved)
            elif entry.is_dir(follow_symlinks=False):
                if max_depth is not None and depth >= max_depth:
                    continue
                if (
                    entry.name in excluded_names
                    or entry.path in excluded_path_strings
                ):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    continue

                key = (info.st_dev, info.st_ino)
                if key not in seen:
                    seen.add(key)
                    stack.append((Path(entry.path), depth + 1))

    return tuple(inner_symlinks)


def _get_declared_paths(
    declared: Sequence[str],
    mode: Literal["rw", "ro"],
    kind: Literal["dir", "file"],
    masked: Sequence[MaskedPath],
    symlink_scan_excludes: tuple[set[str], set[Path]] | None = None,
) -> list[DeclaredPath]:
    environ = dict(os.environ)
    paths: list[DeclaredPath] = []
    for unexpanded in declared:
        expanded = _expand_path(unexpanded, environ)
        parent_symlinks: tuple[Symlink, ...] = ()
        hops: tuple[Path, ...] = ()
        unfollowed_symlink: str | None = None
        if expanded.is_absolute():
            resolved, unfollowed_symlink = resolve_path(expanded)
            # A stopped walk leaves the declared path as it was written: the
            # refusal names that, not the interior link it stopped at.
            if unfollowed_symlink is None:
                expanded = resolved.physical_path
                parent_symlinks = resolved.parent_symlinks
                hops = resolved.hops
        exists = _path_exists(expanded)
        path: DeclaredPath
        match kind:
            case "dir":
                # The whole store, declared as one directory, is not scanned.
                # Inner symlinks only ever add binds for store targets, which
                # that declaration already binds, and warnings for the rest;
                # walking millions of store entries for that took minutes at
                # every launch.
                #
                # The same holds for any directory containing the store, such
                # as /nix or /: scanning it would walk the whole store too, and
                # every store target is already bound. A directory inside the
                # store is still scanned: its targets elsewhere in the store
                # need binding.
                if expanded.is_absolute() and not _NIX_STORE.is_relative_to(expanded):
                    if not _is_scan_excluded(expanded, symlink_scan_excludes):
                        print(
                            f"{INFO_PREFIX} scanning {mode}Dir {expanded} for symlinks",
                            file=sys.stderr,
                        )
                        inner_symlinks = _get_inner_symlinks(
                            expanded, masked, None, symlink_scan_excludes
                        )
                    else:
                        inner_symlinks = ()
                else:
                    inner_symlinks = ()
                path = DeclaredDir(
                    unexpanded_path=unexpanded,
                    expanded_path=expanded,
                    mode=mode,
                    exists=exists,
                    parent_symlinks=parent_symlinks,
                    hops=hops,
                    unfollowed_symlink=unfollowed_symlink,
                    inner_symlinks=inner_symlinks,
                )
            case "file":
                path = DeclaredFile(
                    unexpanded_path=unexpanded,
                    expanded_path=expanded,
                    mode=mode,
                    exists=exists,
                    parent_symlinks=parent_symlinks,
                    hops=hops,
                    unfollowed_symlink=unfollowed_symlink,
                )
            case _:
                assert_never(kind)
        paths.append(path)
    return paths


def _get_masked_paths(
    masked: Sequence[str], kind: Literal["dir", "file"], git: Path
) -> list[MaskedPath]:
    environ = dict(os.environ)
    paths: list[MaskedPath] = []
    for unexpanded in masked:
        expanded = _expand_path(unexpanded, environ)
        hops: tuple[Path, ...] = ()
        unfollowed_symlink: str | None = None
        if expanded.is_absolute():
            resolved, unfollowed_symlink = resolve_path(expanded)
            if unfollowed_symlink is None:
                expanded = resolved.physical_path
                hops = resolved.hops
        exists = expanded.is_absolute() and os.path.lexists(expanded)
        is_dir = exists and not hops and os.path.isdir(expanded)
        is_tracked = False
        if exists:
            try:
                result = subprocess.run(
                    [str(git), "ls-files", "-z", "--", expanded.name],
                    cwd=expanded.parent,
                    capture_output=True,
                    check=False,
                )
                is_tracked = result.returncode == 0 and result.stdout != b""
            except OSError:
                pass
        paths.append(
            MaskedPath(
                unexpanded_path=unexpanded,
                expanded_path=expanded,
                kind=kind,
                exists=exists,
                is_dir=is_dir,
                hops=hops,
                unfollowed_symlink=unfollowed_symlink,
                is_tracked=is_tracked,
            )
        )
    return paths


def _has_controlling_terminal() -> bool:
    # /dev/tty rather than stdin, so a piped stdin does not look like an
    # absent terminal.
    try:
        handle = os.open("/dev/tty", os.O_RDONLY)
    except OSError:
        return False
    os.close(handle)
    return True


def _read_no_new_privs() -> bool:
    try:
        with open("/proc/self/status", encoding="utf-8") as status:
            for line in status:
                key, _, value = line.partition(":")
                if key == "NoNewPrivs":
                    return value.strip() == "1"
    except OSError:
        return False
    return False


def _get_stdin_tty() -> Path | None:
    try:
        return Path(os.ttyname(sys.stdin.fileno()))
    except (OSError, ValueError):
        return None


def _read_closure_paths(closure_paths_file: Path) -> tuple[Path, ...]:
    text = closure_paths_file.read_text(encoding="utf-8")
    lines = text.splitlines()
    paths = [Path(line) for line in lines if line]
    return tuple(paths)


def get_nix_daemon_socket_path() -> Path:
    # Resolved because Determinate Nix on macOS exposes the upstream path as
    # a symlink, which a seatbelt path-literal would not match.
    override = os.environ.get("NIX_DAEMON_SOCKET_PATH")
    if override:
        socket = Path(override)
    else:
        socket = DEFAULT_NIX_DAEMON_SOCKET
    resolved = os.path.realpath(socket)
    return Path(resolved)


def _run_host_nix_command(nix: Path, socket: Path, *args: str) -> str | None:
    """Asks the host's nix about the host's own configuration. Nothing here
    describes the sandbox, which does not exist yet.

    The launching shell's nix settings are stripped, because the daemon never
    read them: a check a shell can answer is not a check. The experimental
    feature is forced on, so a host that has it disabled still answers."""
    environment = dict(os.environ)
    environment.pop("NIX_CONFIG", None)
    environment.pop("NIX_CONF_DIR", None)
    # Empty rather than removed: removing it sends nix to the user's own
    # ~/.config/nix/nix.conf instead.
    environment["NIX_USER_CONF_FILES"] = ""
    # The daemon the sandbox is about to be given, not whatever auto finds.
    environment["NIX_REMOTE"] = "daemon"
    environment["NIX_DAEMON_SOCKET_PATH"] = str(socket)
    try:
        result = subprocess.run(
            [str(nix), "--extra-experimental-features", "nix-command", *args],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=NIX_PROBE_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def _parse_nix_sandbox_setting(
    output: str,
) -> Literal["true", "false", "relaxed"] | None:
    for line in output.splitlines():
        name, separator, value = line.partition(" = ")
        if not separator or name != "sandbox":
            continue
        # Written out rather than matched against a set, so the returned
        # value is the literal type and not a widened str.
        match value.strip():
            case "true":
                return "true"
            case "false":
                return "false"
            case "relaxed":
                return "relaxed"
            case _:
                return None
    return None


def _parse_nix_user_is_trusted(output: str) -> bool | None:
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    trusted = data.get("trusted")
    if isinstance(trusted, bool):
        return trusted
    # Older daemons report the field as 0 or 1. bool is checked first,
    # because bool is an int.
    if isinstance(trusted, int):
        return trusted != 0
    return None


def _read_host_nix_sandbox_setting(
    nix: Path, socket: Path
) -> Literal["true", "false", "relaxed"] | None:
    output = _run_host_nix_command(nix, socket, "config", "show")
    if output is None:
        return None
    return _parse_nix_sandbox_setting(output)


def _read_host_nix_user_is_trusted(nix: Path, socket: Path) -> bool | None:
    # The daemon's own verdict over the socket, not a config read: a client
    # setting cannot move it, and it resolves @group entries for us.
    output = _run_host_nix_command(nix, socket, "store", "info", "--json")
    if output is None:
        return None
    return _parse_nix_user_is_trusted(output)


def _resolv_conf_names_loopback() -> bool:
    # systemd-resolved points /etc/resolv.conf at a stub listener on the
    # host's own loopback, which inside pasta's namespace is a different
    # loopback with nothing on it.
    _LOOPBACK_NAMESERVER = re.compile(r"^nameserver[ \t]+(?:127\.|::1)", re.MULTILINE)
    try:
        text = RESOLV_CONF.read_text(encoding="utf-8")
    except OSError:
        return False
    return _LOOPBACK_NAMESERVER.search(text) is not None


class _CommonHostState(TypedDict):
    """The fields both platforms share, typed so `**` is checked by mypy."""

    workspace_dir: Path
    workspace_dir_exists: bool
    wrapper_config_files: tuple[Path, ...]
    workspace_inner_symlinks: tuple[ResolvedPath, ...]
    launch_dir: Path
    real_home: Path
    uid: int
    gid: int
    term: str | None
    has_controlling_terminal: bool
    declared: tuple[DeclaredPath, ...]
    masked: tuple[MaskedPath, ...]
    git: GitState | None
    git_masked: bool
    closure_paths: tuple[Path, ...]
    nix_daemon_socket: Path | None
    nix_sandbox_setting: Literal["true", "false", "relaxed"] | None
    nix_user_is_trusted: bool | None


def _get_workspace_dir(unexpanded: str, environ: dict[str, str]) -> Path:
    expanded = _expand_path(unexpanded, environ)
    # Left alone when relative, like a declared path: get_launch_refusals
    # refuses it rather than picking a base directory for it.
    if not expanded.is_absolute():
        return expanded
    # Resolved in full, unlike a declared path and like the home below: the
    # default is bash's $PWD, which keeps a symlink that Path.cwd() has
    # already followed, and the grants have to name what the kernel matches.
    return Path(os.path.realpath(expanded))


def _common_host_state(
    spec: SandboxBuildSpecLinux | SandboxBuildSpecDarwin,
) -> _CommonHostState:
    launch_dir = Path.cwd()
    workspace_dir = _get_workspace_dir(spec.workspace_dir, dict(os.environ))
    home = os.environ.get("HOME")
    if not home:
        raise SystemExit(f"{ERROR_PREFIX} HOME is not set")

    git = spec.dependencies.git
    masked_paths: list[MaskedPath] = []
    masked_paths += _get_masked_paths(spec.masked_dirs, "dir", git)
    masked_paths += _get_masked_paths(spec.masked_files, "file", git)

    symlink_scan_excludes = _get_symlink_scan_excludes(spec.symlink_scan_excludes)
    declared_paths: list[DeclaredPath] = []
    declared_paths += _get_declared_paths(
        spec.rw_dirs, "rw", "dir", masked_paths, symlink_scan_excludes
    )
    declared_paths += _get_declared_paths(spec.rw_files, "rw", "file", masked_paths)
    declared_paths += _get_declared_paths(
        spec.ro_dirs, "ro", "dir", masked_paths, symlink_scan_excludes
    )
    declared_paths += _get_declared_paths(spec.ro_files, "ro", "file", masked_paths)

    git_masked = False
    if workspace_dir.is_absolute():
        work_tree_git = _find_work_tree_root(workspace_dir) / ".git"
        git_masked = any(
            mask.expanded_path == work_tree_git and mask.exists and not mask.hops
            for mask in masked_paths
        )
        if git_masked:
            exposed = [workspace_dir] + [
                declared.expanded_path
                for declared in declared_paths
                if isinstance(declared, DeclaredDir)
            ]
            kept: list[MaskedPath] = []
            for mask in masked_paths:
                if mask.expanded_path != work_tree_git:
                    kept.append(mask)
                elif any(work_tree_git.is_relative_to(root) for root in exposed):
                    kept.append(replace(mask, kind="dir" if mask.is_dir else "file"))
            masked_paths = kept

    # A socket rather than mere existence: a single-user install has no daemon
    # to reach, and a leftover regular file at the path is not one either.
    nix_daemon_socket = None
    nix_sandbox_setting: Literal["true", "false", "relaxed"] | None = None
    nix_user_is_trusted: bool | None = None
    if spec.allow_nix:
        path = get_nix_daemon_socket_path()
        if _path_is_socket(path):
            nix_daemon_socket = path
            # None only if the spec disagrees with itself; the checks read
            # that as an unreadable host, which fails closed.
            nix = spec.dependencies.nix
            if nix is not None:
                nix_sandbox_setting = _read_host_nix_sandbox_setting(nix, path)
                nix_user_is_trusted = _read_host_nix_user_is_trusted(nix, path)

    wrapper_config_files: tuple[Path, ...] = ()
    if workspace_dir.is_absolute():
        wrapper_config_files = tuple(
            workspace_dir / name
            for name in ("flake.nix", "flake.lock", "shell.nix", "default.nix")
            if _path_is_file(workspace_dir / name)
        )

    return _CommonHostState(
        workspace_dir=workspace_dir,
        workspace_dir_exists=_path_exists(workspace_dir),
        wrapper_config_files=wrapper_config_files,
        workspace_inner_symlinks=(
            _get_inner_symlinks(
                workspace_dir,
                masked_paths,
                WORKSPACE_INNER_SYMLINK_DEPTH,
                symlink_scan_excludes,
            )
            if workspace_dir.is_absolute()
            else ()
        ),
        launch_dir=launch_dir,
        # Resolved in full, unlike declared paths: the home is only compared,
        # never bound, and it has to match what os.getcwd() reports even
        # when $HOME is itself a symlink.
        real_home=Path(os.path.realpath(home)),
        uid=os.getuid(),
        gid=os.getgid(),
        term=os.environ.get("TERM"),
        has_controlling_terminal=_has_controlling_terminal(),
        declared=tuple(declared_paths),
        masked=tuple(masked_paths),
        git=None if git_masked else read_git_state(git, workspace_dir),
        git_masked=git_masked,
        closure_paths=_read_closure_paths(spec.closure_paths_file),
        nix_daemon_socket=nix_daemon_socket,
        nix_sandbox_setting=nix_sandbox_setting,
        nix_user_is_trusted=nix_user_is_trusted,
    )


def _is_git_root_the_home(host: HostState, git: GitState) -> bool:
    # A home-rooted repo's object store holds the history of tracked
    # dotfiles. A workspace that is the home itself is the exception: the
    # user has already confirmed that the whole home is exposed.
    if host.real_home == git.repo_root:
        return host.workspace_dir != host.real_home
    return git.repo_root in host.real_home.parents


def get_usable_git_state(host: HostState) -> tuple[GitState | None, list[str]]:
    if host.git is None:
        return None, []
    if _is_git_root_the_home(host, host.git):
        return None, [
            f"{WARN_PREFIX} git root resolves to your home directory "
            f"({host.real_home}), which the sandbox will not expose. "
            f"git is disabled for this session."
        ]
    return host.git, []


def get_grantable_repo_root(host: HostState, git: GitState | None) -> Path | None:
    # The work tree root, when granting it adds access the workspace does not
    # already have. Below a work tree root it is what lets git report on files
    # above the workspace, so withholding it would make git status and git
    # diff call them deleted rather than fail.
    #
    # `git` is what get_usable_git_state returned, not host.git: a home-rooted
    # repo has git disabled, and nothing should be granted on its behalf.
    if git is None:
        return None
    if git.work_tree_root == host.workspace_dir:
        return None
    return git.work_tree_root


def get_unexposed_masks(host: HostState) -> list[MaskedPath]:
    git, _ = get_usable_git_state(host)
    repo_root = get_grantable_repo_root(host, git)
    roots = [host.workspace_dir]
    roots += [d.expanded_path for d in host.declared if isinstance(d, DeclaredDir)]
    if repo_root is not None:
        roots.append(repo_root)
    files = [d.expanded_path for d in host.declared if not isinstance(d, DeclaredDir)]
    return [
        mask
        for mask in host.masked
        if mask.expanded_path not in files
        and not any(mask.expanded_path.is_relative_to(r) for r in roots)
    ]


def read_host_state_linux(spec: SandboxBuildSpecLinux) -> HostStateLinux:
    if _path_is_file(SYSTEMD_RESOLV_CONF):
        systemd_resolv_conf = SYSTEMD_RESOLV_CONF
    else:
        systemd_resolv_conf = None
    return HostStateLinux(
        **_common_host_state(spec),
        resolv_conf_names_loopback=_resolv_conf_names_loopback(),
        systemd_resolv_conf=systemd_resolv_conf,
        machine=os.uname().machine,
        ipv6_available=_path_exists(IPV6_SYSCTL_DIR),
        no_new_privs=_read_no_new_privs(),
    )


def read_host_state_darwin(spec: SandboxBuildSpecDarwin) -> HostStateDarwin:
    return HostStateDarwin(**_common_host_state(spec), tty=_get_stdin_tty())
