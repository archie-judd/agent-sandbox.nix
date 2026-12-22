import json
from typing import Any

import pytest

from harness.nix_eval import nix_eval


def _credential(**hosts: Any) -> dict[str, Any]:
    return {"secret": "$SECRET", "placeholder": "dummy", "hosts": hosts}


def test_accepted_credentials_reach_the_spec_without_the_secret() -> None:
    result = nix_eval(
        allowed_domains=["github.com", "gitlab.test/api", "amazonaws.com"],
        injected_credentials={
            "GH_TOKEN": {
                "secret": "$SECRET",
                "placeholder": "dummy",
                "hosts": {
                    "api.github.com": {"scheme": "bearer"},
                    "github.com": {"scheme": "basic", "username": "x-access-token"},
                },
            },
            "GITLAB_TOKEN": {
                "secret": "$OTHER",
                "placeholder": "dummy",
                "hosts": {"gitlab.test": {"scheme": "header", "header": "PRIVATE-TOKEN"}},
            },
            "AWS_SECRET_ACCESS_KEY": {
                "secret": "$AWS",
                "placeholder": "dummy",
                "hosts": {"s3.eu-west-2.amazonaws.com": {"scheme": "aws-sigv4"}},
            },
        },
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["injected_credentials"] == {
        "GH_TOKEN": {
            "placeholder": "dummy",
            "refresh": None,
            "hosts": {
                "api.github.com": [{"scheme": "bearer", "username": None, "header": None}],
                "github.com": [{"scheme": "basic", "username": "x-access-token", "header": None}],
            },
        },
        "GITLAB_TOKEN": {
            "placeholder": "dummy",
            "refresh": None,
            "hosts": {
                "gitlab.test": [{"scheme": "header", "username": None, "header": "PRIVATE-TOKEN"}],
            },
        },
        "AWS_SECRET_ACCESS_KEY": {
            "placeholder": "dummy",
            "refresh": None,
            "hosts": {
                "s3.eu-west-2.amazonaws.com": [{"scheme": "aws-sigv4", "username": None, "header": None}],
            },
        },
    }


def test_a_host_takes_a_list_of_schemes() -> None:
    result = nix_eval(
        allowed_domains=["openrouter.test"],
        injected_credentials={
            "TOKEN": _credential(
                **{
                    "openrouter.test": [
                        {"scheme": "bearer"},
                        {"scheme": "header", "header": "x-api-key"},
                    ]
                }
            )
        },
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["injected_credentials"]["TOKEN"]["hosts"] == {
        "openrouter.test": [
            {"scheme": "bearer", "username": None, "header": None},
            {"scheme": "header", "username": None, "header": "x-api-key"},
        ],
    }


@pytest.mark.parametrize(
    "entries",
    [
        pytest.param(
            [{"scheme": "aws-sigv4"}, {"scheme": "header", "header": "x-api-key"}], id="aws-sigv4 with another"
        ),
        pytest.param([{"scheme": "bearer"}, {"scheme": "basic", "username": "x"}], id="bearer and basic"),
        pytest.param([{"scheme": "bearer"}, {"scheme": "header", "header": "Authorization"}], id="same header"),
    ],
)
def test_a_list_of_schemes_that_clash_is_rejected(entries: list[dict[str, str]]) -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        injected_credentials={"TOKEN": _credential(**{"example.test": entries})},
    )

    assert result.returncode != 0
    assert 'must not include aws-sigv4 or set the same header twice. Invalid: ["example.test"]' in result.stderr


def test_wildcard_domain_allows_any_host() -> None:
    result = nix_eval(
        allowed_domains={"*": "*"},
        injected_credentials={"TOKEN": _credential(**{"api.example.test": {"scheme": "bearer"}})},
    )

    assert result.returncode == 0, result.stderr


def test_unrestricted_network_is_rejected() -> None:
    result = nix_eval(
        injected_credentials={"TOKEN": _credential(**{"api.example.test": {"scheme": "bearer"}})},
    )

    assert result.returncode != 0
    assert "injectedCredentials requires allowedDomains" in result.stderr


def test_refresh_seconds_puts_the_secret_expression_in_the_spec() -> None:
    result = nix_eval(
        allowed_domains=["github.com"],
        injected_credentials={
            "GH_TOKEN": _credential(**{"api.github.com": {"scheme": "bearer"}})
            | {"secret": "$(mint-token)", "refreshSeconds": 600},
        },
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["injected_credentials"]["GH_TOKEN"]["refresh"] == {
        "seconds": 600,
        # Quoted as the env fragment quotes it for declare_secret.
        "secret": '"$(mint-token)"',
    }


@pytest.mark.parametrize(
    "seconds",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
        pytest.param("600", id="string"),
        pytest.param(1.5, id="float"),
        pytest.param(True, id="bool"),
    ],
)
def test_an_invalid_refresh_seconds_is_rejected(seconds: object) -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        injected_credentials={
            "TOKEN": _credential(**{"example.test": {"scheme": "bearer"}}) | {"refreshSeconds": seconds}
        },
    )

    assert result.returncode != 0
    assert "refreshSeconds = <positive int>, optional;" in result.stderr
    assert 'Invalid: ["TOKEN"]' in result.stderr


def test_a_name_that_is_not_an_env_var_is_rejected() -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        injected_credentials={"NOT-A-NAME": _credential(**{"example.test": {"scheme": "bearer"}})},
    )

    assert result.returncode != 0
    assert 'injectedCredentials names must be env var names. Invalid: ["NOT-A-NAME"]' in result.stderr


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param({"placeholder": "dummy", "hosts": {"example.test": {"scheme": "bearer"}}}, id="no secret"),
        pytest.param({"secret": "$SECRET", "hosts": {"example.test": {"scheme": "bearer"}}}, id="no placeholder"),
        pytest.param(_credential(**{"example.test": {"scheme": "bearer"}}) | {"placeholder": ""}, id="empty placeholder"),
        pytest.param(_credential(), id="no hosts"),
        pytest.param(_credential(**{"example.test": []}), id="empty scheme list"),
        pytest.param(_credential(**{"example.test": [{"scheme": "digest"}]}), id="unknown scheme in list"),
        pytest.param(_credential(**{"example.test": {"scheme": "digest"}}), id="unknown scheme"),
        pytest.param(_credential(**{"example.test": {"scheme": "basic"}}), id="basic without username"),
        pytest.param(_credential(**{"example.test": {"scheme": "header"}}), id="header without header"),
        pytest.param(
            _credential(**{"example.test": {"scheme": "aws-sigv4", "header": "x"}}), id="aws-sigv4 with header"
        ),
        pytest.param(
            _credential(**{"example.test": {"scheme": "bearer", "username": "x"}}), id="bearer with username"
        ),
        pytest.param(_credential(**{"example.test": {"scheme": "basic", "username": ""}}), id="empty username"),
        pytest.param(_credential(**{"example.test": {"scheme": "bearer"}}) | {"extra": "x"}, id="unknown field"),
    ],
)
def test_an_invalid_entry_is_rejected(entry: dict[str, Any]) -> None:
    result = nix_eval(allowed_domains=["example.test"], injected_credentials={"TOKEN": entry})

    assert result.returncode != 0
    assert 'injectedCredentials entries must be { secret = <string>;' in result.stderr
    assert 'Invalid: ["TOKEN"]' in result.stderr


def test_a_name_also_set_in_env_is_rejected() -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        env={"TOKEN": "x"},
        injected_credentials={"TOKEN": _credential(**{"example.test": {"scheme": "bearer"}})},
    )

    assert result.returncode != 0
    assert 'injectedCredentials names must not also be set in env. Both: ["TOKEN"]' in result.stderr


def test_a_wildcard_label_is_accepted() -> None:
    result = nix_eval(
        allowed_domains=["amazonaws.com"],
        injected_credentials={"TOKEN": _credential(**{"s3.*.amazonaws.com": {"scheme": "aws-sigv4"}})},
    )

    assert result.returncode == 0, result.stderr
    assert list(json.loads(result.stdout)["injected_credentials"]["TOKEN"]["hosts"]) == ["s3.*.amazonaws.com"]


def test_a_partial_wildcard_label_is_rejected() -> None:
    result = nix_eval(
        allowed_domains=["amazonaws.com"],
        injected_credentials={"TOKEN": _credential(**{"s3.eu-*.amazonaws.com": {"scheme": "aws-sigv4"}})},
    )

    assert result.returncode != 0
    assert 'only as a whole label, as in "s3.*.amazonaws.com". Invalid: ["s3.eu-*.amazonaws.com"]' in result.stderr


@pytest.mark.parametrize(
    "hosts",
    [
        pytest.param(["s3.*.amazonaws.com", "s3.eu-west-2.amazonaws.com"], id="wildcard and exact"),
        pytest.param(["s3.*.amazonaws.com", "*.eu-west-2.amazonaws.com"], id="two wildcards"),
    ],
)
def test_overlapping_hosts_are_rejected(hosts: list[str]) -> None:
    result = nix_eval(
        allowed_domains=["amazonaws.com"],
        injected_credentials={
            "ONE": _credential(**{hosts[0]: {"scheme": "aws-sigv4"}}),
            "TWO": _credential(**{hosts[1]: {"scheme": "aws-sigv4"}}),
        },
    )

    assert result.returncode != 0
    assert "Overlapping" in result.stderr


def test_a_host_in_two_credentials_is_rejected() -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        injected_credentials={
            "ONE": _credential(**{"example.test": {"scheme": "bearer"}}),
            "TWO": _credential(**{"Example.test": {"scheme": "bearer"}}),
        },
    )

    assert result.returncode != 0
    assert (
        'match the same host. Overlapping: ["example.test"]' in result.stderr
    )


def test_a_port_on_an_allowed_domain_key_still_matches_its_host() -> None:
    result = nix_eval(
        allowed_domains={"example.test:8443": "*"},
        injected_credentials={"TOKEN": _credential(**{"example.test": {"scheme": "bearer"}})},
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["injected_credentials"]["TOKEN"]["hosts"] == {
        "example.test": [{"scheme": "bearer", "username": None, "header": None}]
    }


@pytest.mark.parametrize(
    "host",
    [
        pytest.param("other.test", id="unlisted host"),
        pytest.param("notexample.test", id="shared suffix"),
    ],
)
def test_a_host_not_allowed_by_allowed_domains_is_rejected(host: str) -> None:
    result = nix_eval(
        allowed_domains=["example.test"],
        injected_credentials={"TOKEN": _credential(**{host: {"scheme": "bearer"}})},
    )

    assert result.returncode != 0
    assert f'injectedCredentials hosts must be allowed by allowedDomains. Not allowed: ["{host}"]' in result.stderr
