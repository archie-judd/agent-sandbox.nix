import threading
from collections.abc import Iterator
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from harness.build import BuildSandbox
from harness.launch import Launch
from harness.ports import HTTPBIN_PORT

pytestmark = pytest.mark.xdist_group("fixed-ports")


class _EchoAuthorization(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = "\n".join(
            self.headers.get(name) or "" for name in ("Authorization", "X-Api-Key")
        ).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def echo_server() -> Iterator[None]:
    server = ThreadingHTTPServer(("127.0.0.1", HTTPBIN_PORT), _EchoAuthorization)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()


def test_the_proxy_injects_the_secret_the_sandbox_never_sees(
    build_sandbox: BuildSandbox, launch: Launch, echo_server: None
) -> None:
    binary = build_sandbox("injected-credentials", {"httpbinPort": str(HTTPBIN_PORT)})

    result = launch(
        binary,
        'printf "%s\\n" "$TEST_TOKEN"; env | grep -c real-secret; '
        "curl -s --max-time 10 -H 'Authorization: Bearer placeholder-value' https://httpbin.test/",
        env={"SANDBOX_TEST_SECRET": "real-secret"},
    )

    assert result.stdout.splitlines() == ["placeholder-value", "0", "Bearer real-secret"], result.stderr


def test_a_host_with_several_schemes_gets_every_header(
    build_sandbox: BuildSandbox, launch: Launch, echo_server: None
) -> None:
    binary = build_sandbox(
        "injected-credentials",
        {
            "httpbinPort": str(HTTPBIN_PORT),
            "hostEntry": [{"scheme": "bearer"}, {"scheme": "header", "header": "X-Api-Key"}],
        },
    )

    result = launch(
        binary,
        "curl -s --max-time 10 -H 'Authorization: Bearer placeholder-value' "
        "-H 'X-Api-Key: placeholder-value' https://httpbin.test/",
        env={"SANDBOX_TEST_SECRET": "real-secret"},
    )

    assert result.stdout.splitlines() == ["Bearer real-secret", "real-secret"], result.stderr


def test_a_refreshed_secret_reaches_the_proxy_mid_session(
    build_sandbox: BuildSandbox, launch: Launch, echo_server: None, tmp_path: Path
) -> None:
    # Each evaluation on the host mints the next token, as a GitHub App
    # installation token command would.
    counter = tmp_path / "counter"
    counter.write_text("0")
    mint = tmp_path / "mint-token"
    mint.write_text(
        '#!/bin/sh\nn=$(( $(cat "$SANDBOX_TEST_COUNTER") + 1 ))\n'
        'echo "$n" > "$SANDBOX_TEST_COUNTER"\nprintf "token-%s\\n" "$n"\n'
    )
    mint.chmod(0o755)
    binary = build_sandbox(
        "injected-credentials",
        {
            "httpbinPort": str(HTTPBIN_PORT),
            "secret": "$($SANDBOX_TEST_MINT)",
            "refreshSeconds": 1,
        },
    )
    # The client sends the placeholder from its environment, as gh or curl would.
    request = 'curl -s --max-time 10 -H "Authorization: Bearer $TEST_TOKEN" https://httpbin.test/'

    result = launch(
        binary,
        f"{request}; sleep 3; {request}",
        env={"SANDBOX_TEST_MINT": str(mint), "SANDBOX_TEST_COUNTER": str(counter)},
    )

    first, second = result.stdout.splitlines()
    assert first == "Bearer token-1", result.stderr
    assert second.startswith("Bearer token-") and second != first, result.stderr


def test_an_unresolved_secret_is_reported_by_attribute(
    build_sandbox: BuildSandbox, launch: Launch
) -> None:
    binary = build_sandbox("injected-credentials", {"httpbinPort": str(HTTPBIN_PORT)})

    result = launch(binary, "true")

    assert result.returncode == 1
    assert (
        "[ERROR][agent-sandbox.nix] could not resolve these env and injectedCredentials values:"
        in result.stderr
    )
    assert 'injectedCredentials.TEST_TOKEN.secret = "$SANDBOX_TEST_SECRET"' in result.stderr
