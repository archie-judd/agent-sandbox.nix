"""Third entry point, started by prepare when an injected credential sets
refreshSeconds, and alive as long as the proxy. It evaluates those secrets
again on the host and sends the proxy a complete credentials document each
time one changes. stdin carries the secrets launch.sh resolved, once; stdout
is the proxy's stdin; stderr is proxy.log, which never sees a value."""

import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

from launcher.lib.build_spec import InjectedCredentialSpec, load_build_spec
from launcher.lib.credentials import build_proxy_credentials, read_secrets

ProxyCredentials = dict[str, list[dict[str, str]]]


# At launch a slow expression only delays the start, with someone watching.
# Here a hung one would stall every credential's refresh unseen, so each
# evaluation is bounded: never longer than its own interval, so it cannot run
# into the next one, and never longer than a minute, which no token command
# should need.
MAX_EVALUATION_SECONDS = 60.0


def evaluation_timeout(refresh_seconds: int) -> float:
    return min(float(refresh_seconds), MAX_EVALUATION_SECONDS)


def evaluate_secret(shell: Path, expression: str, timeout: float) -> str | None:
    """What launch.sh's declare_secret does: the same bash, -u and pipefail,
    stderr discarded, trailing newlines stripped as its command substitution
    strips them. An empty value counts as a failure here, unlike at launch: a
    token command that failed inside "$(...)" yields one, and sending it would
    replace a working token with nothing.

    Raises subprocess.TimeoutExpired past the timeout, once the evaluation's
    whole process group is dead: killing bash alone would leave a "$(...)"
    child holding the output pipe open."""
    process = subprocess.Popen(
        [str(shell), "-u", "-o", "pipefail", "-c", f"printf '%s' {expression}"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        stdout, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
        process.communicate()
        raise
    if process.returncode != 0:
        return None
    try:
        value = stdout.decode("utf-8").rstrip("\n")
    except UnicodeDecodeError:
        return None
    return value or None


def _log(message: str) -> None:
    # The proxy's own timestamp format, since both write to proxy.log.
    print(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}", file=sys.stderr)


def refresh_credentials(
    injected_credentials: Mapping[str, InjectedCredentialSpec],
    secrets: dict[str, str],
    evaluate: Callable[[str, float], str | None],
    send: Callable[[ProxyCredentials], None],
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Runs until send raises, which it does once the proxy has gone. A
    failed or timed-out evaluation keeps the previous value and is tried
    again at the next interval, not sooner."""
    refreshes = {
        name: credential.refresh
        for name, credential in injected_credentials.items()
        if credential.refresh is not None
    }
    start = clock()
    due = {name: start + refresh.seconds for name, refresh in refreshes.items()}
    while True:
        sleep(max(0.0, min(due.values()) - clock()))
        now = clock()
        changed: list[str] = []
        for name, refresh in sorted(refreshes.items()):
            if due[name] > now:
                continue
            due[name] = now + refresh.seconds
            try:
                value = evaluate(refresh.secret, evaluation_timeout(refresh.seconds))
            except subprocess.TimeoutExpired:
                _log(f"{name}: refresh timed out")
                continue
            if value is None:
                _log(f"could not refresh {name}, keeping the previous value")
                continue
            if value != secrets[name]:
                secrets[name] = value
                changed.append(name)
        if changed:
            send(build_proxy_credentials(injected_credentials, secrets))
            _log(f"refreshed {', '.join(changed)}")


def _send(credentials: ProxyCredentials) -> None:
    sys.stdout.write(json.dumps(credentials) + "\n")
    sys.stdout.flush()


def main() -> None:
    spec = load_build_spec(Path(sys.argv[1]))
    secrets = read_secrets(sys.stdin.buffer)
    sys.stdin.close()
    try:
        refresh_credentials(
            spec.injected_credentials,
            secrets,
            lambda expression, timeout: evaluate_secret(spec.shell, expression, timeout),
            _send,
        )
    except (BrokenPipeError, KeyboardInterrupt):
        # The proxy has gone, so the session has too. Pointing stdout at
        # /dev/null stops the interpreter's exit-time flush raising again.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


if __name__ == "__main__":
    main()
