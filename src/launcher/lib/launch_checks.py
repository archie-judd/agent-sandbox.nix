import sys
from pathlib import Path

from launcher.lib.build_spec import SandboxBuildSpecDarwin, SandboxBuildSpecLinux
from launcher.lib.constants import ERROR_PREFIX, ISSUES_URL, WARN_PREFIX
from launcher.lib.host_state import (
    DeclaredDir,
    DeclaredPath,
    HostStateDarwin,
    HostStateLinux,
    MaskedPath,
    get_grantable_repo_root,
    get_nix_daemon_socket_path,
    get_usable_git_state,
)
from launcher.lib.launch_config.linux.seccomp import SUPPORTED_MACHINES

_AFFIRMATIVE = frozenset({"y", "Y", "yes", "Yes", "YES"})


def _get_declared_label(declared: DeclaredPath) -> str:
    if isinstance(declared, DeclaredDir):
        return f"{declared.mode}Dir"
    return f"{declared.mode}File"


def _origin_suffix(declared: DeclaredPath | MaskedPath) -> str:
    if declared.unexpanded_path == str(declared.expanded_path):
        return ""
    return f' (declared as "{declared.unexpanded_path}")'


def _get_missing_binds(host: HostStateLinux | HostStateDarwin) -> list[DeclaredPath]:
    return [declared for declared in host.declared if not declared.exists]


def _get_unfollowed_symlinks(
    host: HostStateLinux | HostStateDarwin,
) -> list[DeclaredPath]:
    return [
        declared
        for declared in host.declared
        if declared.unfollowed_symlink is not None
    ]


def _get_relative_paths(host: HostStateLinux | HostStateDarwin) -> list[DeclaredPath]:
    return [
        declared
        for declared in host.declared
        if not declared.expanded_path.is_absolute()
    ]


def _get_workspace_refusal(host: HostStateLinux | HostStateDarwin) -> str | None:
    if not host.workspace_dir.is_absolute():
        return (
            f"{host.workspace_dir}: declared as workspaceDir but is not an "
            f"absolute path; write it out in full or use $HOME"
        )
    if not host.workspace_dir_exists:
        return f"{host.workspace_dir}: declared as workspaceDir but does not exist"
    return None


def _is_workspace_above_home(host: HostStateLinux | HostStateDarwin) -> bool:
    if host.workspace_dir == Path("/"):
        return True
    return host.workspace_dir in host.real_home.parents


def _is_workspace_home(host: HostStateLinux | HostStateDarwin) -> bool:
    return host.workspace_dir == host.real_home


def _get_nested_bind_conflicts(
    host: HostStateDarwin,
) -> list[tuple[DeclaredPath, str]]:
    """Declared paths that would collide when planted into the sandbox home.

    A path declared inside another resolves through the symlink planted
    earlier and back out into the real home, where ln -sfn would destroy the
    user's real file at launch.
    """
    conflicts: list[tuple[DeclaredPath, str]] = []
    planted: list[DeclaredPath] = []

    for declared in host.declared:
        if not declared.expanded_path.is_relative_to(host.real_home):
            continue

        for earlier in planted:
            if declared.expanded_path == earlier.expanded_path:
                conflicts.append(
                    (
                        declared,
                        f"it is already declared as "
                        f"{_get_declared_label(earlier)}. Declare it once.",
                    )
                )
                break
            if declared.expanded_path.is_relative_to(earlier.expanded_path):
                conflicts.append(
                    (
                        declared,
                        f"it is nested inside {earlier.expanded_path}, which is also "
                        f"declared as {_get_declared_label(earlier)}. Nested binds are "
                        f"not supported.",
                    )
                )
                break
            if earlier.expanded_path.is_relative_to(declared.expanded_path):
                conflicts.append(
                    (
                        declared,
                        f"{earlier.expanded_path} is declared as "
                        f"{_get_declared_label(earlier)} and is nested inside it. "
                        f"Overlapping binds are not supported.",
                    )
                )
                break

        planted.append(declared)

    return conflicts



def _get_mask_refusals(
    spec: SandboxBuildSpecLinux | SandboxBuildSpecDarwin,
    host: HostStateLinux | HostStateDarwin,
) -> list[str]:
    git, _ = get_usable_git_state(host)
    repo_root = get_grantable_repo_root(host, git)
    roots = [host.workspace_dir]
    roots += [d.expanded_path for d in host.declared if isinstance(d, DeclaredDir)]
    if repo_root is not None:
        roots.append(repo_root)
    files = [d.expanded_path for d in host.declared if not isinstance(d, DeclaredDir)]
    exposed = list(roots) + files
    if spec.allow_nix:
        exposed.append(Path("/nix/store"))
    else:
        exposed += list(host.closure_paths)

    refusals: list[str] = []
    for mask in host.masked:
        path = mask.expanded_path
        label = "maskedDir" if mask.kind == "dir" else "maskedFile"
        prefix = f"{path}: declared as {label} but"
        suffix = _origin_suffix(mask)
        if not path.is_absolute():
            refusals.append(
                f"{prefix} is not an absolute path; write it out in full or "
                f"use $HOME{suffix}"
            )
            continue
        if mask.unfollowed_symlink is not None:
            refusals.append(f"{prefix} {mask.unfollowed_symlink}{suffix}")
            continue
        if mask.exists and not mask.hops and mask.is_dir != (mask.kind == "dir"):
            if mask.is_dir:
                problem = "it is a directory; declare it in maskedDirs"
            else:
                problem = "it is not a directory; declare it in maskedFiles"
            refusals.append(f"{prefix} {problem}{suffix}")
            continue
        if host.git is not None and path.is_relative_to(host.git.common_dir):
            refusals.append(
                f"{prefix} it is inside the git directory "
                f"{host.git.common_dir}, which cannot be masked{suffix}"
            )
            continue
        if path not in files and not any(path.is_relative_to(r) for r in roots):
            refusals.append(
                f"{prefix} the sandbox does not expose it, so there is nothing "
                f"to mask{suffix}"
            )
            continue
        if mask.kind == "dir":
            inside = [host.workspace_dir] + [d.expanded_path for d in host.declared]
            if host.git is not None:
                inside.append(host.git.common_dir)
            contained = [
                other
                for other in inside
                if other != path and other.is_relative_to(path)
            ]
            if contained:
                refusals.append(
                    f"{prefix} it contains {contained[0]}, which the sandbox "
                    f"binds separately. Overlapping masks are not supported"
                    f"{suffix}"
                )
                continue
        if mask.hops:
            target = mask.hops[-1]
            if any(target == e or target.is_relative_to(e) for e in exposed):
                refusals.append(
                    f"{prefix} it is a symlink to {target}, which the sandbox "
                    f"still exposes, so masking the link would not hide it"
                    f"{suffix}"
                )
    return refusals

def _confirm_on_terminal() -> bool:
    # /dev/tty rather than stdin, so this neither consumes input meant for
    # the agent nor auto-answers itself when stdin is a pipe. There is
    # deliberately no flag or environment variable to skip it.
    try:
        with open("/dev/tty", "w", encoding="utf-8") as terminal:
            terminal.write(f"{WARN_PREFIX} continue? [y/N] ")
            terminal.flush()
        with open("/dev/tty", "r", encoding="utf-8") as terminal:
            reply = terminal.readline()
    except OSError as error:
        # Said out loud so a broken terminal does not look like a decline.
        print(
            f"{ERROR_PREFIX} could not ask for confirmation on /dev/tty: {error}",
            file=sys.stderr,
        )
        return False
    return reply.strip() in _AFFIRMATIVE


def _confirm_home_workspace_launch(host: HostStateLinux | HostStateDarwin) -> bool:
    print(
        f"{WARN_PREFIX} launching from your home directory ({host.real_home}).",
        file=sys.stderr,
    )
    print(
        f"{WARN_PREFIX} the launch directory is bound read-write, so the agent "
        f"can read and modify everything under it. Your home is not masked in "
        f"this session.",
        file=sys.stderr,
    )
    return _confirm_on_terminal()


def _confirm_unsandboxed_nix_builds(host: HostStateLinux | HostStateDarwin) -> bool:
    """Every line here is about the host's nix daemon, which runs outside the
    sandbox and is not configured by this wrapper."""
    match host.nix_sandbox_setting:
        case "false":
            state = (
                "your nix daemon builds without a sandbox: the host's nix "
                "config sets sandbox = false"
            )
        case "relaxed":
            state = (
                "your nix daemon lets a derivation opt out of its sandbox: "
                "the host's nix config sets sandbox = relaxed, and the agent "
                "is the one writing the derivations"
            )
        case _:
            state = (
                "could not read whether your nix daemon sandboxes its builds "
                "from the host's nix config"
            )
    print(f"{WARN_PREFIX} {state}.", file=sys.stderr)
    print(
        f"{WARN_PREFIX} set sandbox = true in /etc/nix/nix.conf, or "
        f"nix.settings.sandbox on NixOS and nix-darwin, and restart the "
        f"daemon.",
        file=sys.stderr,
    )
    return _confirm_on_terminal()


def get_launch_refusals(
    spec: SandboxBuildSpecLinux | SandboxBuildSpecDarwin,
    host: HostStateLinux | HostStateDarwin,
) -> tuple[str, ...]:
    """Every reason this launch must not proceed. Empty means allowed."""
    refusals: list[str] = []

    relative = _get_relative_paths(host)
    for declared in relative:
        refusals.append(
            f"{declared.expanded_path}: declared as "
            f"{_get_declared_label(declared)} but is not an absolute path; "
            f"write it out in full or use $HOME"
            f"{_origin_suffix(declared)}"
        )

    unfollowed = _get_unfollowed_symlinks(host)
    for declared in unfollowed:
        refusals.append(
            f"{declared.expanded_path}: declared as "
            f"{_get_declared_label(declared)} but "
            f"{declared.unfollowed_symlink}"
            f"{_origin_suffix(declared)}"
        )

    for declared in _get_missing_binds(host):
        if declared in relative or declared in unfollowed:
            continue
        refusals.append(
            f"{declared.expanded_path}: declared as "
            f"{_get_declared_label(declared)} but does not exist"
            f"{_origin_suffix(declared)}"
        )

    if spec.platform == "darwin" and isinstance(host, HostStateDarwin):
        for declared, problem in _get_nested_bind_conflicts(host):
            refusals.append(
                f"{declared.expanded_path}: declared as "
                f"{_get_declared_label(declared)} but {problem}"
                f"{_origin_suffix(declared)}"
            )

    # Fail closed: the default AF_UNIX denial is a security control.
    if (
        spec.platform == "linux"
        and isinstance(host, HostStateLinux)
        and not spec.allow_unix_sockets
        and host.machine not in SUPPORTED_MACHINES
    ):
        supported = ", ".join(sorted(SUPPORTED_MACHINES))
        refusals.append(
            f"no AF_UNIX seccomp filter is available for this machine "
            f"({host.machine}; supported: {supported}). Set "
            f"allowUnixSockets = true to launch without the denial."
        )

    if (
        spec.platform == "linux"
        and isinstance(host, HostStateLinux)
        and host.no_new_privs
    ):
        refusals.append(
            f"cannot launch with no_new_privs set, which some editor terminals "
            f"(buildFHSEnv, Flatpak) and systemd units set. Launch from another "
            f"terminal, or open an issue at {ISSUES_URL} if you can't."
        )

    # Refused rather than warned: the store grant allowNix trades away is
    # already paid by launch time, and nothing inside would say why nix fails.
    if spec.allow_nix and host.nix_daemon_socket is None:
        refusals.append(
            f"no nix daemon socket at {get_nix_daemon_socket_path()}, which "
            f"allowNix = true needs. Set NIX_DAEMON_SOCKET_PATH if the daemon "
            f"listens elsewhere."
        )

    # Refused, not warned: the sandbox keeps the launching uid, and the daemon
    # authenticates the socket by uid, so a trusted user's agent is trusted
    # too. Nix documents that trust as equivalent to root on the host.
    if spec.allow_nix and host.nix_daemon_socket is not None:
        if host.nix_user_is_trusted:
            refusals.append(
                "you are a trusted user of the host's nix daemon, so "
                "allowNix = true would let the agent set nix daemon settings, such as"
                " sandbox = false, which nix documents as equivalent to root access to"
                " the host."
            )
        elif host.nix_user_is_trusted is None:
            refusals.append(
                f"could not determine whether you are a trusted user of the host's nix "
                f"daemon at {host.nix_daemon_socket}. allowNix = true is refused rather"
                " than assumed safe, because a trusted client can set daemon settings, "
                "which nix documents as equivalent to root access to the host."
            )

    # Before the guards below, which compare against the workspace and mean
    # nothing if it is not a usable path.
    workspace_refusal = _get_workspace_refusal(host)
    if workspace_refusal is not None:
        refusals.append(workspace_refusal)
        return tuple(refusals)

    if _is_workspace_above_home(host):
        refusals.append(
            f"refusing to launch from {host.workspace_dir}: it sits above your "
            f"home directory ({host.real_home}), and the launch directory is "
            f"always writable inside the sandbox."
        )
        return tuple(refusals)

    refusals += _get_mask_refusals(spec, host)

    # Confirmed rather than refused: an unsandboxed daemon is the macOS
    # default, and the fix is a root-level change to the host's nix config.
    # `is False` is the verified-untrusted case, the only one to get here
    # without the refusal above having fired already.
    if (
        spec.allow_nix
        and host.nix_daemon_socket is not None
        and host.nix_user_is_trusted is False
        and host.nix_sandbox_setting != "true"
    ):
        setting = host.nix_sandbox_setting or "unreadable"
        if not host.has_controlling_terminal:
            refusals.append(
                f"refusing to launch: allowNix = true needs confirmation that "
                f"the host's nix daemon sandboxes its builds "
                f"(sandbox = {setting}), and there is no terminal to confirm "
                f"on."
            )
        elif not _confirm_unsandboxed_nix_builds(host):
            refusals.append(
                f"launching with allowNix = true against the host's nix "
                f"daemon (sandbox = {setting}) was declined."
            )

    if _is_workspace_home(host):
        if not host.has_controlling_terminal:
            refusals.append(
                f"refusing to launch from your home directory ({host.real_home}) "
                f"with no terminal to confirm on."
            )
        elif not _confirm_home_workspace_launch(host):
            refusals.append(
                f"launching from your home directory ({host.real_home}) was declined."
            )

    return tuple(refusals)
