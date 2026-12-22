import dataclasses
import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from harness.builders import make_spec_darwin, make_spec_linux
from launcher.lib.build_spec import (
    CredentialHostSpec,
    InjectedCredentialSpec,
    ProxySpec,
    SandboxBuildSpecDarwin,
    SandboxBuildSpecLinux,
)
from launcher.lib.constants import CA_CERT, JAVA_TRUSTSTORE, LAUNCH_PID, SESSION_RETENTION
from launcher.lib.session_state import (
    _prune_sessions_root,
    _start_proxy,
    create_java_truststore,
    create_proxy_state,
    kill_proxy,
)

SESSION_COUNT = SESSION_RETENTION + 5


def _session(root: Path, index: int) -> Path:
    return root / f"20200101-{index:06d}-1234-sandboxed-bash"


def _populate(root: Path) -> None:
    for index in range(1, SESSION_COUNT + 1):
        _session(root, index).mkdir(parents=True)


def _dead_pid() -> int:
    process = subprocess.Popen(["true"])
    process.wait()
    return process.pid


def test_the_oldest_sessions_beyond_the_limit_are_removed(tmp_path: Path) -> None:
    _populate(tmp_path)

    _prune_sessions_root(tmp_path)

    remaining = sorted(path.name for path in tmp_path.iterdir())
    expected = sorted(_session(tmp_path, index).name for index in range(6, SESSION_COUNT + 1))
    assert remaining == expected


def test_a_running_session_survives_however_old(tmp_path: Path) -> None:
    _populate(tmp_path)
    (_session(tmp_path, 1) / LAUNCH_PID).write_text(str(os.getpid()))

    _prune_sessions_root(tmp_path)

    assert _session(tmp_path, 1).is_dir()


def test_a_session_with_a_dead_pid_is_removed(tmp_path: Path) -> None:
    _populate(tmp_path)
    (_session(tmp_path, 2) / LAUNCH_PID).write_text(str(_dead_pid()))

    _prune_sessions_root(tmp_path)

    assert not _session(tmp_path, 2).exists()


def test_the_proxy_gets_only_the_redirect_variable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    envs: list[dict[str, str]] = []

    def record(argv: list[str], **kwargs: Any) -> None:
        envs.append(kwargs["env"])

    monkeypatch.setattr(subprocess, "Popen", record)
    monkeypatch.setenv("HOST_SECRET", "secret")
    proxy = ProxySpec(
        binary=Path("/nix/store/proxy/bin/sandbox-proxy"),
        allowlist_file=Path("/nix/store/allowlist.json"),
        redirects={"httpbin.test": "127.0.0.1:1"},
    )

    _start_proxy(proxy, tmp_path)

    assert envs == [{"SANDBOX_PROXY_REDIRECT": "httpbin.test=127.0.0.1:1"}]


def test_the_proxy_receives_the_credentials_on_stdin(tmp_path: Path) -> None:
    binary = tmp_path / "sandbox-proxy"
    binary.write_text('#!/bin/sh\nIFS= read -r line\nprintf %s "$line" > "$2.stdin"\necho 1234\n')
    binary.chmod(0o755)
    proxy = ProxySpec(binary=binary, allowlist_file=tmp_path / "allowlist.json", redirects={})
    injected = {
        "GH_TOKEN": InjectedCredentialSpec(
            placeholder="dummy",
            hosts={"api.github.com": (CredentialHostSpec(scheme="bearer", username=None, header=None),)},
        ),
    }
    spec = dataclasses.replace(make_spec_linux(), proxy=proxy, injected_credentials=injected)

    state = create_proxy_state(spec, tmp_path, {"GH_TOKEN": "real"}, tmp_path / "spec.json")
    kill_proxy(state)

    assert state is not None and state.port == 1234
    received = json.loads((tmp_path / f"{CA_CERT}.stdin").read_text())
    assert received == {"api.github.com": [{"header": "Authorization", "value": "Bearer real"}]}


_PROXY = ProxySpec(
    binary=Path("/nix/store/proxy/bin/sandbox-proxy"),
    allowlist_file=Path("/nix/store/allowlist.json"),
    redirects={},
)


def _java_spec(
    make_spec: Callable[..., SandboxBuildSpecLinux | SandboxBuildSpecDarwin],
    openssl: Path,
    bundle: Path,
) -> SandboxBuildSpecLinux | SandboxBuildSpecDarwin:
    return dataclasses.replace(
        make_spec(openssl=openssl),
        java_proxy_integration=True,
        proxy=_PROXY,
        cacert_no_trust_rules_bundle=bundle,
    )


def test_no_java_truststore_without_a_proxy(tmp_path: Path) -> None:
    spec = dataclasses.replace(
        make_spec_linux(openssl=tmp_path / "openssl"), java_proxy_integration=True
    )

    assert create_java_truststore(spec, tmp_path, tmp_path) is None


def test_no_java_truststore_without_java_proxy_integration(tmp_path: Path) -> None:
    spec = dataclasses.replace(
        _java_spec(make_spec_linux, tmp_path / "openssl", tmp_path / "bundle.crt"),
        java_proxy_integration=False,
    )

    assert create_java_truststore(spec, tmp_path, tmp_path) is None


@pytest.mark.parametrize(
    "make_spec",
    [pytest.param(make_spec_linux, id="linux"), pytest.param(make_spec_darwin, id="darwin")],
)
def test_the_java_truststore_holds_the_host_roots_and_the_proxy_ca(
    make_spec: Callable[..., SandboxBuildSpecLinux | SandboxBuildSpecDarwin],
    tmp_path: Path,
) -> None:
    argv_file = tmp_path / "argv"
    openssl = tmp_path / "openssl"
    openssl.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$@\" > '{argv_file}'\n"
        'while [ "$1" != -out ]; do shift; done\n'
        'printf fake > "$2"\n'
    )
    openssl.chmod(0o755)
    bundle = tmp_path / "ca-no-trust-rules-bundle.crt"
    destination = tmp_path / "tmp"
    destination.mkdir()

    truststore = create_java_truststore(
        _java_spec(make_spec, openssl, bundle), tmp_path, destination
    )

    assert truststore == destination / JAVA_TRUSTSTORE
    assert (destination / JAVA_TRUSTSTORE).read_text() == "fake"
    assert argv_file.read_text().splitlines() == [
        "pkcs12",
        "-export",
        "-nokeys",
        "-in",
        str(bundle),
        "-certfile",
        str(tmp_path / CA_CERT),
        "-jdktrust",
        "anyExtendedKeyUsage",
        "-passout",
        "pass:changeit",
        "-out",
        str(destination / JAVA_TRUSTSTORE),
    ]


def test_a_failed_openssl_refuses_the_launch(tmp_path: Path) -> None:
    openssl = tmp_path / "openssl"
    openssl.write_text("#!/bin/sh\necho 'bad input' >&2\nexit 3\n")
    openssl.chmod(0o755)
    spec = _java_spec(make_spec_linux, openssl, tmp_path / "bundle.crt")

    with pytest.raises(SystemExit, match="openssl pkcs12 exited with status 3: bad input"):
        create_java_truststore(spec, tmp_path, tmp_path)
