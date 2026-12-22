import io
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from launcher.lib.build_spec import (
    CredentialHostSpec,
    CredentialRefreshSpec,
    InjectedCredentialSpec,
)
from launcher.lib.credentials import read_secrets, write_secrets
from launcher.refresh_credentials import (
    ProxyCredentials,
    evaluate_secret,
    evaluation_timeout,
    refresh_credentials,
)

_BEARER = (CredentialHostSpec(scheme="bearer", username=None, header=None),)


class _Stop(Exception):
    pass


class _Clock:
    """Time that moves only when the loop sleeps, and stops it after a while."""

    def __init__(self, until: float) -> None:
        self.now = 0.0
        self.until = until

    def sleep(self, seconds: float) -> None:
        self.now += seconds
        if self.now > self.until:
            raise _Stop

    def time(self) -> float:
        return self.now


def _injected() -> dict[str, InjectedCredentialSpec]:
    return {
        "GH_TOKEN": InjectedCredentialSpec(
            placeholder="dummy",
            hosts={"api.github.com": _BEARER},
            refresh=CredentialRefreshSpec(seconds=10, secret='"$(mint-token)"'),
        ),
        "STATIC_TOKEN": InjectedCredentialSpec(placeholder="dummy", hosts={"static.test": _BEARER}),
    }


# A value the fake evaluator raises TimeoutExpired for.
_TIMES_OUT = "<times out>"


def _run(
    injected: dict[str, InjectedCredentialSpec],
    values: dict[str, list[str | None]],
    until: float,
) -> tuple[list[ProxyCredentials], list[tuple[float, str]]]:
    clock = _Clock(until)
    sent: list[ProxyCredentials] = []
    evaluated: list[tuple[float, str]] = []

    def evaluate(expression: str, timeout: float) -> str | None:
        evaluated.append((clock.now, expression))
        value = values[expression].pop(0)
        if value == _TIMES_OUT:
            raise subprocess.TimeoutExpired(expression, timeout)
        return value

    with pytest.raises(_Stop):
        refresh_credentials(
            injected,
            {"GH_TOKEN": "first", "STATIC_TOKEN": "static", "AWS": "aws"},
            evaluate,
            sent.append,
            sleep=clock.sleep,
            clock=clock.time,
        )
    return sent, evaluated


def test_a_changed_secret_sends_the_whole_document() -> None:
    sent, evaluated = _run(_injected(), {'"$(mint-token)"': ["second", "third"]}, until=25)

    assert evaluated == [(10, '"$(mint-token)"'), (20, '"$(mint-token)"')]
    assert sent == [
        {
            "api.github.com": [{"header": "Authorization", "value": f"Bearer {token}"}],
            "static.test": [{"header": "Authorization", "value": "Bearer static"}],
        }
        for token in ("second", "third")
    ]


def test_an_unchanged_secret_sends_nothing() -> None:
    sent, _ = _run(_injected(), {'"$(mint-token)"': ["first"]}, until=15)

    assert sent == []


def test_a_failed_refresh_keeps_the_old_value_and_logs_only_the_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sent, _ = _run(_injected(), {'"$(mint-token)"': [None, "second"]}, until=25)

    assert [document["api.github.com"][0]["value"] for document in sent] == ["Bearer second"]
    stderr = capsys.readouterr().err
    assert "could not refresh GH_TOKEN, keeping the previous value" in stderr
    assert "refreshed GH_TOKEN" in stderr
    assert "first" not in stderr and "second" not in stderr


def test_a_timed_out_refresh_keeps_the_old_value_and_logs_only_the_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sent, _ = _run(_injected(), {'"$(mint-token)"': [_TIMES_OUT, "second"]}, until=25)

    assert [document["api.github.com"][0]["value"] for document in sent] == ["Bearer second"]
    stderr = capsys.readouterr().err
    assert "GH_TOKEN: refresh timed out" in stderr
    assert "first" not in stderr and "mint-token" not in stderr


def test_the_timeout_is_the_interval_capped_at_a_minute() -> None:
    assert evaluation_timeout(10) == 10
    assert evaluation_timeout(1800) == 60


def test_each_credential_keeps_its_own_interval() -> None:
    injected = _injected() | {
        "AWS": InjectedCredentialSpec(
            placeholder="dummy",
            hosts={"s3.eu-west-2.amazonaws.com": _BEARER},
            refresh=CredentialRefreshSpec(seconds=25, secret='"$AWS"'),
        ),
    }

    _, evaluated = _run(
        injected,
        {'"$(mint-token)"': ["a", "b", "c", "d", "e"], '"$AWS"': ["x", "y"]},
        until=55,
    )

    assert evaluated == [
        (10, '"$(mint-token)"'),
        (20, '"$(mint-token)"'),
        (25, '"$AWS"'),
        (30, '"$(mint-token)"'),
        (40, '"$(mint-token)"'),
        (50, '"$AWS"'),
        (50, '"$(mint-token)"'),
    ]


def test_secrets_round_trip_through_the_launch_format() -> None:
    stream = io.BytesIO()
    write_secrets(stream, {"GH_TOKEN": "real", "OTHER": "a=b c"})

    assert read_secrets(io.BytesIO(stream.getvalue())) == {"GH_TOKEN": "real", "OTHER": "a=b c"}


@pytest.fixture
def bash() -> Path:
    found = shutil.which("bash")
    if found is None:
        pytest.skip("needs bash")
    return Path(found)


def test_a_secret_is_evaluated_as_launch_sh_evaluates_it(
    bash: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REFRESH_TEST_SECRET", "real")

    assert evaluate_secret(bash, '"$REFRESH_TEST_SECRET"', 10) == "real"
    assert evaluate_secret(bash, '"$(printf \'%s\\n\\n\' "$REFRESH_TEST_SECRET")"', 10) == "real"


@pytest.mark.parametrize(
    "expression",
    [
        pytest.param('"$REFRESH_TEST_UNSET"', id="unset variable"),
        pytest.param('"$(false)"', id="failed command"),
        pytest.param("", id="empty"),
    ],
)
def test_a_failed_or_empty_evaluation_is_none(
    bash: Path, monkeypatch: pytest.MonkeyPatch, expression: str
) -> None:
    monkeypatch.delenv("REFRESH_TEST_UNSET", raising=False)

    assert evaluate_secret(bash, expression, 10) is None


def test_a_slow_evaluation_times_out_with_its_whole_process_group(bash: Path) -> None:
    # The sleep runs in a "$(...)" child holding the output pipe, so this
    # returns promptly only if that child is killed along with bash.
    start = time.monotonic()

    with pytest.raises(subprocess.TimeoutExpired):
        evaluate_secret(bash, '"$(sleep 30; echo late)"', 0.5)

    assert time.monotonic() - start < 10
