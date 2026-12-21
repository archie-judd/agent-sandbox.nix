"""Computes the macOS launch: the argv and the seatbelt profile. Seatbelt is
last-match-wins, so the order the sections are assembled in is what is
enforced."""

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from launcher.lib.build_spec import SandboxBuildSpecDarwin
from launcher.lib.constants import (
    CA_BUNDLE,
    CA_CERT,
    DECLARED_ENV,
    DECLARED_ENV_DIR,
    NO_PROXY_HOSTS,
    PASSWD,
    PROXY_LISTEN_HOST,
    SEATBELT_PROFILE,
    WARN_PREFIX,
)
from launcher.lib.git_state import (
    GitState,
)
from launcher.lib.host_state import (
    DeclaredDir,
    HostStateDarwin,
    get_grantable_repo_root,
    get_usable_git_state,
)
from launcher.lib.launch_config.darwin import seatbelt
from launcher.lib.launch_config.shared import (
    NIX_STORE,
    SandboxLaunchConfig,
    get_java_proxy_env,
    get_sessions_root_warnings,
    get_store_symlink_targets,
    get_wrapper_config_warnings,
)
from launcher.lib.session_state import SessionStateDarwin

SANDBOX_EXEC = Path("/usr/bin/sandbox-exec")
SYSTEM_ENV = Path("/usr/bin/env")


@dataclass(frozen=True, kw_only=True)
class SandboxLaunchConfigDarwin(SandboxLaunchConfig):
    seatbelt_profile_lines: tuple[str, ...]
    # (link inside the sandbox home, real path it points at)
    home_symlinks: tuple[tuple[Path, Path], ...]


def _get_ancestors(start: Path, stop: Path) -> list[Path]:
    # Seatbelt needs file-read-metadata on every intermediate directory, or
    # reaching an allowed subpath fails with EPERM during path resolution.
    ancestors: list[Path] = []
    current = start.parent
    while current != stop and current != Path("/"):
        ancestors.append(current)
        current = current.parent
    return ancestors


def _get_traversal_ancestors(
    host: HostStateDarwin,
    session: SessionStateDarwin,
    git: GitState | None,
    store_targets: Sequence[Path],
) -> list[Path]:
    # From the workspace and from the common git dir, not from repo_root: the
    # repo_root grant is withheld at a work tree root, and it was what
    # supplied the steps down to the git dir. Metadata only, so this permits
    # the walk without exposing anything along it.
    ancestors = _get_ancestors(host.workspace_dir, host.real_home)
    if git is not None:
        ancestors += _get_ancestors(git.common_dir, host.real_home)
    # A declared path reached through a symlinked parent is resolved through
    # the link node, which the grants derived from the physical path never
    # name. Metadata on the link only: it exposes nothing the link points at.
    for declared in host.declared:
        ancestors += _get_ancestors(declared.expanded_path, host.real_home)
        for link in declared.parent_symlinks:
            ancestors.append(link.path)
            ancestors += _get_ancestors(link.path, host.real_home)

    # A symlink target deep inside a store path needs the steps down to it
    # stat-able; its own grant covers the target and below, not the way in.
    # The walk stops at /nix/store, which NIX_STORE already makes stat-able.
    for target in store_targets:
        ancestors += _get_ancestors(target, NIX_STORE)

    # The sandbox HOME and TMPDIR sit inside the session directory, so the
    # walk down to them has to be stat-able the whole way. It runs to "/"
    # rather than stopping at the real home: the sessions root is
    # relocatable, and may not be under the home at all.
    ancestors.append(session.session_dir)
    ancestors += _get_ancestors(session.session_dir, Path("/"))

    seen: set[Path] = set()
    unique: list[Path] = []
    for ancestor in ancestors:
        if ancestor not in seen:
            seen.add(ancestor)
            unique.append(ancestor)
    return unique


def _get_git_discovery_dirs(host: HostStateDarwin) -> list[Path]:
    return _get_ancestors(host.workspace_dir, Path("/")) + [Path("/")]


def _get_home_symlinks(
    host: HostStateDarwin, sandbox_home: Path
) -> list[tuple[Path, Path]]:
    # Only paths under the real home need a link; anything else is reachable
    # at its own absolute path. Overlapping declarations are refused before
    # this runs.
    planted: list[tuple[Path, Path]] = []
    for declared in host.declared:
        path = declared.expanded_path
        if not path.is_relative_to(host.real_home):
            continue
        planted.append((sandbox_home / path.relative_to(host.real_home), path))
    return planted


@dataclass(frozen=True, kw_only=True)
class _UnixSocketScope:
    # rw files are excluded from writable: bind() refuses an existing path.
    writable: tuple[Path, ...]
    connect_dirs: tuple[Path, ...]
    connect_files: tuple[Path, ...]
    nested_ro_dirs: tuple[Path, ...]
    nested_ro_files: tuple[Path, ...]


def _get_unix_socket_scope(
    host: HostStateDarwin, repo_root: Path | None, sandbox_tmpdir: Path
) -> _UnixSocketScope:
    # The repository root joins the connect set: build servers keep their
    # rendezvous sockets at the build root (.bsp, .bloop, nailgun), not the
    # module directory the agent was launched in. It arrives already gated by
    # get_grantable_repo_root, so at a work tree root there is nothing to add:
    # the build root is the workspace, which is in `writable` below.
    #
    # The session tmpdir joins the bind set: tools create their IPC sockets
    # under $TMPDIR. The directory is sandbox-private, so no host listener
    # can live there.
    writable = [host.workspace_dir, sandbox_tmpdir]
    for declared in host.declared:
        if isinstance(declared, DeclaredDir) and declared.mode == "rw":
            writable.append(declared.expanded_path)

    connect_dirs: list[Path] = []
    connect_files: list[Path] = []
    if repo_root is not None:
        connect_dirs.append(repo_root)
    nested_ro_dirs: list[Path] = []
    nested_ro_files: list[Path] = []
    for declared in host.declared:
        if declared.mode != "ro":
            continue
        path = declared.expanded_path
        is_dir = isinstance(declared, DeclaredDir)
        (connect_dirs if is_dir else connect_files).append(path)
        if any(path.is_relative_to(directory) for directory in writable):
            (nested_ro_dirs if is_dir else nested_ro_files).append(path)
    return _UnixSocketScope(
        writable=tuple(writable),
        connect_dirs=tuple(connect_dirs),
        connect_files=tuple(connect_files),
        nested_ro_dirs=tuple(nested_ro_dirs),
        nested_ro_files=tuple(nested_ro_files),
    )


def _get_nested_ro_paths(
    host: HostStateDarwin, git_dir: Path | None
) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    """
    Fetch all the ro paths that are declared under a writable path, so they can be
    emitted with deny-write rules in the seatbelt profile. This is needed because
    seatbelt is last-match-wins.
    """
    writable = [host.workspace_dir]
    if git_dir is not None:
        writable.append(git_dir)
    for declared in host.declared:
        if isinstance(declared, DeclaredDir) and declared.mode == "rw":
            writable.append(declared.expanded_path)

    nested_dirs: list[Path] = []
    nested_files: list[Path] = []
    for declared in host.declared:
        if declared.mode != "ro":
            continue
        path = declared.expanded_path
        if not any(path.is_relative_to(directory) for directory in writable):
            continue
        if isinstance(declared, DeclaredDir):
            nested_dirs.append(path)
        else:
            nested_files.append(path)
    return tuple(nested_dirs), tuple(nested_files)



def _get_mask_ancestors(host: HostStateDarwin) -> list[Path]:
    writable = [host.workspace_dir]
    for declared in host.declared:
        if isinstance(declared, DeclaredDir) and declared.mode == "rw":
            writable.append(declared.expanded_path)

    ancestors: list[Path] = []
    for mask in host.masked:
        if not mask.exists or mask.hops:
            continue
        roots = [
            root for root in writable if mask.expanded_path.is_relative_to(root)
        ]
        if not roots:
            continue
        outermost = min(roots, key=lambda root: len(root.parts))
        for ancestor in _get_ancestors(mask.expanded_path, outermost):
            if ancestor not in ancestors:
                ancestors.append(ancestor)
    return ancestors

def _get_passwd(host: HostStateDarwin) -> str:
    # A single fabricated user: the host's real /etc/passwd would hand over
    # every account name and home path on the machine.
    return f"user:x:{host.uid}:{host.gid}:sandbox user:{host.real_home}:/bin/sh\n"


def _get_computed_env(
    spec: SandboxBuildSpecDarwin,
    host: HostStateDarwin,
    session: SessionStateDarwin,
    git: GitState | None,
) -> list[str]:
    declared_env = session.session_dir / DECLARED_ENV_DIR / DECLARED_ENV
    pairs = [
        f"HOME={session.sandbox_home}",
        f"SHELL={spec.shell}",
        f"PATH={spec.sandbox_path}",
        f"PKG_CONFIG_PATH={spec.pkg_config_path}",
        f"SSL_CERT_DIR={spec.cacert_dir}",
        f"TMPDIR={session.sandbox_tmpdir}",
        f"CLAUDE_CODE_TMPDIR={session.sandbox_tmpdir}",
        f"AGENT_SANDBOX_DECLARED_ENV={declared_env}",
        "GIT_CONFIG_COUNT=1",
        "GIT_CONFIG_KEY_0=user.useConfigOnly",
        "GIT_CONFIG_VALUE_0=true",
    ]
    if host.term is not None:
        pairs.insert(1, f"TERM={host.term}")
    if git is not None:
        pairs.append("AGENT_SANDBOX_GIT_ENABLED=1")
    if "chromium" in spec.allow_headless_browsers:
        pairs += [
            f"MAC_CHROMIUM_TMPDIR={session.sandbox_tmpdir}",
            f"CFFIXED_USER_HOME={session.sandbox_home}",
        ]
    if "firefox" in spec.allow_headless_browsers:
        library = session.sandbox_home / "Library"
        pairs += [
            f"MOZ_APP_DATA={library / 'Application Support' / 'Firefox'}",
            f"MOZ_LOCAL_APP_DATA={library / 'Caches' / 'Firefox'}",
            "MOZ_DISABLE_CONTENT_SANDBOX=1",
            "MOZ_DISABLE_GMP_SANDBOX=1",
            "MOZ_DISABLE_RDD_SANDBOX=1",
            "MOZ_DISABLE_SOCKET_PROCESS_SANDBOX=1",
            "MOZ_DISABLE_GPU_SANDBOX=1",
            "MOZ_DISABLE_UTILITY_SANDBOX=1",
        ]

    if session.proxy is None:
        pairs += [
            f"SSL_CERT_FILE={spec.cacert_bundle}",
            f"NIX_SSL_CERT_FILE={spec.cacert_bundle}",
        ]
        return pairs

    bundle = session.session_dir / CA_BUNDLE
    cert = session.session_dir / CA_CERT
    proxy_url = f"http://{PROXY_LISTEN_HOST}:{session.proxy.port}"
    pairs += [
        f"SSL_CERT_FILE={bundle}",
        f"NIX_SSL_CERT_FILE={bundle}",
        f"NODE_EXTRA_CA_CERTS={cert}",
        f"REQUESTS_CA_BUNDLE={bundle}",
        f"HTTP_PROXY={proxy_url}",
        f"HTTPS_PROXY={proxy_url}",
        f"http_proxy={proxy_url}",
        f"https_proxy={proxy_url}",
    ]
    # Only when a port is actually open: with none, a loopback request is
    # better refused by the proxy, which says so in proxy.log, than dropped
    # by the seatbelt, which says nothing.
    if (
        spec.allowed_host_ports is None
        or spec.allowed_host_ports
        or spec.allow_headless_browsers
    ):
        pairs += [
            f"NO_PROXY={NO_PROXY_HOSTS}",
            f"no_proxy={NO_PROXY_HOSTS}",
        ]
    return pairs


def _get_profile_lines(
    spec: SandboxBuildSpecDarwin,
    host: HostStateDarwin,
    session: SessionStateDarwin,
    git: GitState | None,
    store_targets: Sequence[Path],
) -> list[str]:
    repo_root_parent = git.repo_root.parent if git is not None else None
    git_dir = git.common_dir if git is not None else None
    repo_root = get_grantable_repo_root(host, git)

    lines: list[str] = []
    lines += seatbelt.HEADER
    lines += seatbelt.PROCESS_CONTROL
    lines += seatbelt.SYSCTLS
    lines += seatbelt.process_exec(host.workspace_dir)
    lines += seatbelt.MACH_IPC
    if "chromium" in spec.allow_headless_browsers:
        lines += seatbelt.HEADLESS_BROWSERS_CHROMIUM
    if "firefox" in spec.allow_headless_browsers:
        lines += seatbelt.HEADLESS_BROWSERS_FIREFOX

    if session.proxy is None:
        lines += seatbelt.network_open(spec.allowed_host_ports)
    else:
        lines += seatbelt.network_restricted(
            session.proxy.port, spec.allowed_host_ports, spec.published_ports
        )

    # After the network rules, so the allows outrank open mode's blanket
    # unix-socket deny by last-match. Before nix_support, so the nested-ro
    # denies can never shadow the daemon socket allow.
    if spec.allow_unix_sockets:
        scope = _get_unix_socket_scope(host, repo_root, session.sandbox_tmpdir)
        lines += seatbelt.unix_sockets(
            scope.writable,
            scope.connect_dirs,
            scope.connect_files,
            scope.nested_ro_dirs,
            scope.nested_ro_files,
        )
    elif "chromium" in spec.allow_headless_browsers:
        lines += seatbelt.unix_sockets((session.sandbox_tmpdir,), (), (), (), ())

    if host.nix_daemon_socket is not None:
        lines += seatbelt.nix_support(host.nix_daemon_socket)

    lines += seatbelt.device_nodes(host.tty)
    lines += seatbelt.SYSTEM_LIBRARIES
    if session.proxy is None:
        ca_bundle, ca_cert = None, None
    else:
        ca_bundle = session.session_dir / CA_BUNDLE
        ca_cert = session.session_dir / CA_CERT
    lines += seatbelt.dns_tls(session.session_dir / PASSWD, ca_bundle, ca_cert)
    declared_env = session.session_dir / DECLARED_ENV_DIR / DECLARED_ENV
    lines += [
        "",
        ";; Declared environment file",
        f'(allow file-read-metadata (literal "{declared_env.parent}"))',
        f'(allow file-read* (literal "{declared_env}"))',
    ]
    lines += seatbelt.KEYCHAINS
    lines += seatbelt.temp_dirs(session.sandbox_tmpdir)
    lines += seatbelt.NIX_STORE_METADATA
    lines += seatbelt.traversal(host.real_home, session.sandbox_home, repo_root_parent)
    lines += seatbelt.sandbox_home(session.sandbox_home)
    lines += seatbelt.workspace(host.workspace_dir, repo_root, git_dir)
    lines += seatbelt.TIMEZONE
    lines += seatbelt.declared_paths(host.declared)
    lines += seatbelt.closure(host.closure_paths)
    lines += seatbelt.symlink_targets(store_targets)
    lines += seatbelt.ancestor_metadata(
        _get_traversal_ancestors(host, session, git, store_targets)
    )
    lines += seatbelt.git_discovery_metadata(_get_git_discovery_dirs(host))

    nested_ro_dirs, nested_ro_files = _get_nested_ro_paths(host, git_dir)
    lines += seatbelt.nested_ro_protection(nested_ro_dirs, nested_ro_files)

    # Last, so they outrank every allow above, including a declared rwDir
    # that happens to contain the gitdir.
    if git is not None:
        lines += seatbelt.git_protection(
            git.protected_dirs, tuple(git.protected_files.keys()), git.readonly_dirs
        )

    applied = [mask for mask in host.masked if mask.exists and not mask.hops]
    lines += seatbelt.masked_paths(
        [mask.expanded_path for mask in applied if mask.kind == "dir"],
        [mask.expanded_path for mask in applied if mask.kind == "file"],
        _get_mask_ancestors(host),
    )
    return lines


def compute_launch_config(
    spec: SandboxBuildSpecDarwin,
    host: HostStateDarwin,
    session: SessionStateDarwin,
) -> SandboxLaunchConfigDarwin:
    git, warnings = get_usable_git_state(host)
    warnings += get_sessions_root_warnings(host, session.session_dir)
    warnings += get_wrapper_config_warnings(host)

    # allowNix exposes the whole store, so nothing a symlink names needs a
    # grant of its own; without it, only the closure is already exposed.
    if spec.allow_nix:
        exposed = [NIX_STORE]
    else:
        exposed = list(host.closure_paths)
    exposed += [
        declared.expanded_path
        for declared in host.declared
        if isinstance(declared, DeclaredDir)
    ]
    exposed.append(host.workspace_dir)
    repo_root = get_grantable_repo_root(host, git)
    if repo_root is not None:
        exposed.append(repo_root)
    if git is not None:
        exposed.append(git.common_dir)
    store_targets, target_warnings = get_store_symlink_targets(
        host.declared, host.workspace_inner_symlinks, exposed, host.masked
    )
    warnings += target_warnings
    warnings += [
        f"{WARN_PREFIX} {mask.expanded_path} is masked but tracked by git, so "
        f"its contents stay readable through git history."
        for mask in host.masked
        if mask.is_tracked and not host.git_masked
    ]

    argv_before_env = [str(SYSTEM_ENV), "-i"] + _get_computed_env(spec, host, session, git)
    argv_after_env = [
        str(SANDBOX_EXEC),
        "-f",
        str(session.session_dir / SEATBELT_PROFILE),
        str(spec.pre_entry_script),
        str(host.workspace_dir),
        str(spec.sandboxed_binary),
    ]

    ca_bundle = (
        ()
        if session.proxy is None
        else (spec.cacert_bundle, session.session_dir / CA_CERT)
    )

    if session.proxy is None:
        append_env: tuple[str, ...] = (
            "JAVA_TOOL_OPTIONS=-Djava.net.preferIPv4Stack=true",
        )
    elif session.java_truststore is None:
        append_env = ()
    else:
        append_env = get_java_proxy_env(
            PROXY_LISTEN_HOST,
            session.proxy.port,
            str(session.java_truststore),
            str(session.sandbox_home),
        )

    return SandboxLaunchConfigDarwin(
        argv_before_env=tuple(argv_before_env),
        argv_after_env=tuple(argv_after_env),
        append_env=append_env,
        passwd=_get_passwd(host),
        ca_bundle=ca_bundle,
        cleanup=(
            session.sandbox_home,
            session.sandbox_tmpdir,
            session.session_dir / DECLARED_ENV_DIR / DECLARED_ENV,
        ),
        cleanup_if_empty=(),
        warnings=tuple(warnings),
        seatbelt_profile_lines=tuple(
            _get_profile_lines(spec, host, session, git, store_targets)
        ),
        home_symlinks=tuple(_get_home_symlinks(host, session.sandbox_home)),
    )
