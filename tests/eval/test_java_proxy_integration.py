import json

from harness.nix_eval import nix_eval


def test_java_proxy_integration_is_off_by_default() -> None:
    result = nix_eval(allowed_domains=[])
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["java_proxy_integration"] is False
    assert spec["dependencies"]["openssl"] is None


def test_openssl_with_java_proxy_integration() -> None:
    result = nix_eval(allowed_domains=[], java_proxy_integration=True)
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["java_proxy_integration"] is True
    assert spec["dependencies"]["openssl"].endswith("/bin/openssl")


def test_java_proxy_integration_requires_allowed_domains() -> None:
    result = nix_eval(java_proxy_integration=True)
    assert result.returncode != 0
    assert "javaProxyIntegration requires allowedDomains" in result.stderr


def test_java_proxy_integration_must_be_a_boolean() -> None:
    result = nix_eval(allowed_domains=[], java_proxy_integration="yes")
    assert result.returncode != 0
    assert "javaProxyIntegration must be a boolean" in result.stderr
