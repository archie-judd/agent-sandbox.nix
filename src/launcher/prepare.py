"""First entry point. Prints the session directory and nothing else: launch.sh
captures stdout."""

import os
import sys
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Mapping, assert_never

from launcher.lib.build_spec import (
    SandboxBuildSpec,
    SandboxBuildSpecDarwin,
    SandboxBuildSpecLinux,
    load_build_spec,
)
from launcher.lib.constants import (
    ERROR_PREFIX,
    INFO_PREFIX,
    LAUNCH_LOG,
    SECRETS_FD,
    WARN_PREFIX,
)
from launcher.lib.credentials import read_secrets
from launcher.lib.host_state import (
    HostState,
    MaskedPath,
    get_unexposed_masks,
    read_host_state_darwin,
    read_host_state_linux,
)
from launcher.lib.launch_checks import get_launch_refusals
from launcher.lib.launch_config.darwin import compute as darwin_compute
from launcher.lib.launch_config.linux import compute as linux_compute
from launcher.lib.launch_config.write import (
    write_launch_config_darwin,
    write_launch_config_linux,
)
from launcher.lib.launch_log import (
    write_launch_crash,
    write_launch_outcome,
    write_launch_refusals,
    write_launch_request,
)
from launcher.lib.session_state import (
    SessionState,
    SessionStateDarwin,
    create_darwin_sandbox_home,
    create_darwin_sandbox_tmpdir,
    create_firefox_policies,
    create_java_truststore,
    create_nss_db,
    create_proxy_state,
    create_session_dir,
    kill_proxy,
    remove_sandbox_dir,
)


def _refuse_launch(session_dir: Path, refusals: tuple[str, ...]) -> None:
    if not refusals:
        return
    write_launch_refusals(session_dir / LAUNCH_LOG, refusals)
    for refusal in refusals:
        print(f"{ERROR_PREFIX} {refusal}", file=sys.stderr)
    print(f"{ERROR_PREFIX} this launch was recorded in {session_dir}", file=sys.stderr)
    raise SystemExit(1)


def _print_launch_summary(
    spec: SandboxBuildSpec, host: HostState, session_dir: Path
) -> None:
    print(f"{INFO_PREFIX} version: {spec.version}", file=sys.stderr)
    # The widest grant in the profile, and the only one not written in the
    # config. Printed physical, because that is what the rules match.
    print(f"{INFO_PREFIX} workspace: {host.workspace_dir}", file=sys.stderr)
    if host.git_masked:
        print(
            f"{INFO_PREFIX} git: masked, the agent has no git access",
            file=sys.stderr,
        )
    print(f"{INFO_PREFIX} session: {session_dir}", file=sys.stderr)


def _get_unexposed_mask_warnings(masks: list[MaskedPath]) -> tuple[str, ...]:
    warnings: list[str] = []
    for mask in masks:
        label = "maskedDir" if mask.kind == "dir" else "maskedFile"
        suffix = ""
        if mask.unexpanded_path != str(mask.expanded_path):
            suffix = f' (declared as "{mask.unexpanded_path}")'
        warnings.append(
            f"{WARN_PREFIX} {mask.expanded_path}: declared as {label} but the "
            f"sandbox does not expose it, so the mask is skipped{suffix}"
        )
    return tuple(warnings)


def _print_warnings(warnings: tuple[str, ...]) -> None:
    for warning in warnings:
        print(warning, file=sys.stderr)


def _prepare_launch_linux(
    spec: SandboxBuildSpecLinux, session_dir: Path, secrets: Mapping[str, str]
) -> Path:
    host = read_host_state_linux(spec)
    _refuse_launch(session_dir, get_launch_refusals(spec, host))
    unexposed = get_unexposed_masks(host)
    host = replace(host, masked=tuple(m for m in host.masked if m not in unexposed))

    with ExitStack() as stack:
        proxy = create_proxy_state(spec, session_dir, secrets)
        stack.callback(kill_proxy, proxy)

        nss_db = create_nss_db(spec, session_dir)
        if nss_db is not None:
            stack.callback(remove_sandbox_dir, nss_db)

        firefox_policies = create_firefox_policies(spec, session_dir)

        java_truststore = create_java_truststore(spec, session_dir, session_dir)

        session = SessionState(
            session_dir=session_dir,
            proxy=proxy,
            nss_db=nss_db,
            firefox_policies=firefox_policies,
            java_truststore=java_truststore,
        )
        config = linux_compute.compute_launch_config(spec, host, session)
        write_launch_config_linux(config, session)
        # Committed: from here the proxy is cleanup_launch's to kill, off the
        # pid just written to the session directory.
        stack.pop_all()

    warnings = _get_unexposed_mask_warnings(unexposed) + config.warnings
    write_launch_outcome(session_dir / LAUNCH_LOG, host, session, warnings)
    _print_launch_summary(spec, host, session_dir)
    _print_warnings(host.scan_warnings + warnings)
    return session_dir


def _prepare_launch_darwin(
    spec: SandboxBuildSpecDarwin, session_dir: Path, secrets: Mapping[str, str]
) -> Path:
    host = read_host_state_darwin(spec)
    _refuse_launch(session_dir, get_launch_refusals(spec, host))
    unexposed = get_unexposed_masks(host)
    host = replace(host, masked=tuple(m for m in host.masked if m not in unexposed))

    with ExitStack() as stack:
        sandbox_home = create_darwin_sandbox_home(session_dir)
        stack.callback(remove_sandbox_dir, sandbox_home)
        sandbox_tmpdir = create_darwin_sandbox_tmpdir(session_dir)
        stack.callback(remove_sandbox_dir, sandbox_tmpdir)
        proxy = create_proxy_state(spec, session_dir, secrets)
        stack.callback(kill_proxy, proxy)

        java_truststore = create_java_truststore(spec, session_dir, sandbox_tmpdir)

        session = SessionStateDarwin(
            session_dir=session_dir,
            proxy=proxy,
            nss_db=None,
            firefox_policies=None,
            java_truststore=java_truststore,
            sandbox_home=sandbox_home,
            sandbox_tmpdir=sandbox_tmpdir,
        )
        config = darwin_compute.compute_launch_config(spec, host, session)
        write_launch_config_darwin(config, session)
        stack.pop_all()

    warnings = _get_unexposed_mask_warnings(unexposed) + config.warnings
    write_launch_outcome(session_dir / LAUNCH_LOG, host, session, warnings)
    _print_launch_summary(spec, host, session_dir)
    _print_warnings(host.scan_warnings + warnings)
    return session_dir


def prepare_launch(spec_path: Path, now: datetime) -> Path:
    spec = load_build_spec(spec_path)
    secrets: dict[str, str] = {}
    if spec.injected_credentials:
        with os.fdopen(SECRETS_FD, "rb") as stream:
            secrets = read_secrets(stream)
    # Created before anything can refuse the launch, so a refused run still
    # has somewhere to record why.
    session_dir = create_session_dir(spec, now)
    log_file = session_dir / LAUNCH_LOG
    write_launch_request(log_file, session_dir, spec_path, spec, Path(os.getcwd()), now)

    # SystemExit passes through unrecorded: a refusal has already written its
    # own section, and the proxy failures name proxy.log.
    try:
        match spec:
            case SandboxBuildSpecLinux():
                return _prepare_launch_linux(spec, session_dir, secrets)
            case SandboxBuildSpecDarwin():
                return _prepare_launch_darwin(spec, session_dir, secrets)
            case _:
                assert_never(spec)
    except (Exception, KeyboardInterrupt) as error:
        write_launch_crash(log_file, error)
        raise


def main() -> None:
    print(prepare_launch(Path(sys.argv[1]), datetime.now()))


if __name__ == "__main__":
    main()
