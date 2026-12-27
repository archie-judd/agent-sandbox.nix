from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from launcher.lib.constants import WARN_PREFIX
from launcher.lib.host_state import DeclaredDir, DeclaredPath, HostState, MaskedPath
from launcher.lib.symlinks import ResolvedPath

NIX_STORE = Path("/nix/store")


@dataclass(frozen=True, kw_only=True)
class SandboxLaunchConfig:
    # Two segments because the declared environment is injected between them
    # by launch.sh; those values never enter Python.
    argv_before_env: tuple[str, ...]
    argv_after_env: tuple[str, ...]
    append_env: tuple[str, ...]
    passwd: str
    ca_bundle: tuple[Path, ...]
    cleanup: tuple[Path, ...]
    # Removed only if still empty: content something wrote there in the
    # meantime is not ours to delete.
    cleanup_if_empty: tuple[Path, ...]
    warnings: tuple[str, ...]


def is_already_bound(path: Path, prefixes: Sequence[Path]) -> bool:
    return any(path == prefix or prefix in path.parents for prefix in prefixes)


def get_java_proxy_env(
    proxy_host: str, proxy_port: int, truststore: str, user_home: str | None
) -> tuple[str, ...]:
    java_tool_options = (
        f'-Djavax.net.ssl.trustStore="{truststore}" '
        "-Djavax.net.ssl.trustStoreType=PKCS12 "
        "-Djavax.net.ssl.trustStorePassword=changeit "
        f"-Dhttp.proxyHost={proxy_host} -Dhttp.proxyPort={proxy_port} "
        f"-Dhttps.proxyHost={proxy_host} -Dhttps.proxyPort={proxy_port}"
    )
    if user_home is not None:
        java_tool_options += f' -Duser.home="{user_home}"'
    return (
        "MAVEN_ARGS=-Daether.connector.http.useSystemProperties=true "
        "-Daether.transport.apache.useSystemProperties=true",
        f"JAVA_TOOL_OPTIONS={java_tool_options}",
    )


def get_store_symlink_targets(
    declared: Sequence[DeclaredPath],
    workspace_inner_symlinks: Sequence[ResolvedPath],
    prefixes: Sequence[Path],
    masked: Sequence[MaskedPath],
) -> tuple[tuple[Path, ...], list[str]]:
    """The symlink targets a platform should expose read-only, and the
    warnings for the ones it should not.

    Targets are kept only when in the nix store: anywhere else would let an
    agent plant a symlink that expands the sandbox on the next launch. Store
    paths are immutable and agent-unwritable.
    """
    # Files, then directories, then the symlinks inside those directories:
    # that order decides which of two paths leading to one target is the one
    # that reports it.
    files = [entry for entry in declared if not isinstance(entry, DeclaredDir)]
    dirs = [entry for entry in declared if isinstance(entry, DeclaredDir)]

    chains: list[tuple[Path, Sequence[Path]]] = [
        (entry.expanded_path, entry.hops) for entry in [*files, *dirs]
    ]
    chains += [
        (inner.physical_path, inner.hops)
        for entry in dirs
        for inner in entry.inner_symlinks
    ]
    chains += [(inner.physical_path, inner.hops) for inner in workspace_inner_symlinks]

    bound = set(prefixes)

    targets: list[Path] = []
    warnings: list[str] = []
    resolved: set[Path] = set()

    for link, hops in chains:
        if any(
            link == mask.expanded_path
            or (mask.kind == "dir" and link.is_relative_to(mask.expanded_path))
            for mask in masked
        ):
            continue
        for landing in hops:
            if landing in resolved:
                continue
            resolved.add(landing)
            # Inlined rather than is_already_bound, for speed: that scans
            # every prefix and builds Paths for each, which took minutes with
            # a large closure and many inner symlinks. Same test, so the two
            # must be kept in step.
            if landing in bound or not bound.isdisjoint(landing.parents):
                continue
            if NIX_STORE not in landing.parents:
                warnings.append(
                    f"{WARN_PREFIX} ignoring symlink to {landing}: outside "
                    f"permitted paths. Declare it as a rwDir, rwFile, roDir or "
                    f"roFile to allow access."
                )
                continue
            targets.append(landing)
            bound.add(landing)

    targets = [
        target
        for target in targets
        if not any(other in target.parents for other in targets)
    ]
    return tuple(targets), warnings


def get_wrapper_config_warnings(host: HostState) -> list[str]:
    def is_protected(path: Path) -> bool:
        for declared in host.declared:
            if declared.mode != "ro" or declared.hops:
                continue
            if isinstance(declared, DeclaredDir):
                if path.is_relative_to(declared.expanded_path):
                    return True
            elif path == declared.expanded_path:
                return True
        for mask in host.masked:
            if not mask.exists or mask.hops:
                continue
            if mask.kind == "dir":
                if path.is_relative_to(mask.expanded_path):
                    return True
            elif path == mask.expanded_path:
                return True
        return False

    def join(names: list[str]) -> str:
        if len(names) == 1:
            return names[0]
        return f"{', '.join(names[:-1])} and {names[-1]}"

    warnings: list[str] = []
    names = [
        path.name
        for path in host.wrapper_config_files
        if path not in host.wrapper_config_symlinks and not is_protected(path)
    ]
    if len(names) == 1:
        warnings.append(
            f"{WARN_PREFIX} {names[0]} is writable inside the sandbox. "
            f"Add it to roFiles to prevent the agent editing it."
        )
    elif names:
        warnings.append(
            f"{WARN_PREFIX} {join(names)} are writable inside the sandbox. "
            f"Add them to roFiles to prevent the agent editing them."
        )
    links = [path.name for path in host.wrapper_config_symlinks]
    if len(links) == 1:
        warnings.append(
            f"{WARN_PREFIX} {links[0]} is a symlink, which masking cannot "
            f"protect. The agent can replace it. Make it a regular file to "
            f"prevent this."
        )
    elif links:
        warnings.append(
            f"{WARN_PREFIX} {join(links)} are symlinks, which masking cannot "
            f"protect. The agent can replace them. Make them regular files to "
            f"prevent this."
        )
    return warnings


def get_tracked_mask_warnings(host: HostState) -> list[str]:
    if host.git_masked:
        return []
    by_rule: dict[str, list[MaskedPath]] = {}
    for mask in host.masked:
        if mask.is_tracked:
            by_rule.setdefault(mask.unexpanded_path, []).append(mask)
    warnings: list[str] = []
    for rule, masks in by_rule.items():
        paths = sorted((mask.expanded_path for mask in masks), key=str)
        suffix = ""
        if len(paths) > 1 or rule != str(paths[0]):
            suffix = f' (declared as "{rule}")'
        if len(paths) == 1:
            warnings.append(
                f"{WARN_PREFIX} {paths[0]} is masked but tracked by git, so its "
                f"contents stay readable through git history.{suffix}"
            )
            continue
        if len(paths) == 2:
            listed = f"{paths[0]} and {paths[1]}"
        else:
            others = len(paths) - 2
            noun = "other" if others == 1 else "others"
            listed = f"{paths[0]}, {paths[1]} and {others} {noun}"
            suffix += ". launch.log lists them all."
        warnings.append(
            f"{WARN_PREFIX} {listed} are masked but tracked by git, so their "
            f"contents stay readable through git history.{suffix}"
        )
    return warnings


def get_sessions_root_warnings(host: HostState, session_dir: Path) -> list[str]:
    # A warning rather than a refusal: an rwDir on $HOME/.local/state is a
    # plausible accident, and the sessions root is relocatable.
    sessions_root = session_dir.parent
    warnings = []
    for declared in host.declared:
        if declared.mode != "rw":
            continue
        if not sessions_root.is_relative_to(declared.expanded_path):
            continue
        warnings.append(
            f"{WARN_PREFIX} {declared.expanded_path} is declared read-write and "
            f"contains this sandbox's own session records ({sessions_root})."
        )
    return warnings
