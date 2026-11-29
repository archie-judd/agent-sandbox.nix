import json

from harness.nix_eval import nix_eval


def test_no_openssl_without_allowed_domains() -> None:
    result = nix_eval()
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["dependencies"]["openssl"] is None


def test_openssl_with_allowed_domains() -> None:
    result = nix_eval(allowed_domains=[])
    assert result.returncode == 0, result.stderr
    spec = json.loads(result.stdout)
    assert spec["dependencies"]["openssl"].endswith("/bin/openssl")
