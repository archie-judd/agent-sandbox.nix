import json

import pytest

from harness.nix_eval import nix_eval


def test_defaults_to_false_without_openssl() -> None:
    result = nix_eval()
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["java_proxy_integration"] is False
    assert spec["dependencies"]["openssl"] is None


def test_accepted_with_allowed_domains() -> None:
    result = nix_eval(java_proxy_integration=True, allowed_domains=[])
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["java_proxy_integration"] is True
    assert spec["dependencies"]["openssl"].endswith("/bin/openssl")


def test_requires_allowed_domains() -> None:
    result = nix_eval(java_proxy_integration=True)
    assert result.returncode != 0
    assert "javaProxyIntegration requires allowedDomains" in result.stderr


@pytest.mark.parametrize(
    "value",
    [pytest.param("true", id="string"), pytest.param(1, id="integer")],
)
def test_non_boolean_is_rejected(value: object) -> None:
    result = nix_eval(java_proxy_integration=value, allowed_domains=[])
    assert result.returncode != 0
    assert "javaProxyIntegration must be a boolean" in result.stderr
