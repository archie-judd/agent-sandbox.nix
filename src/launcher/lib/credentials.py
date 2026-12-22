import base64
from typing import IO, BinaryIO, Mapping, assert_never

from launcher.lib.build_spec import CredentialHostSpec, InjectedCredentialSpec
from launcher.lib.constants import ERROR_PREFIX


def read_secrets(stream: BinaryIO) -> dict[str, str]:
    secrets: dict[str, str] = {}
    for entry in stream.read().split(b"\0"):
        if not entry:
            continue
        name, _, value = entry.decode("utf-8").partition("=")
        secrets[name] = value
    return secrets


def write_secrets(stream: IO[bytes], secrets: Mapping[str, str]) -> None:
    """The format read_secrets reads, which launch.sh writes."""
    for name, value in secrets.items():
        stream.write(f"{name}={value}".encode("utf-8") + b"\0")


def build_proxy_credentials(
    injected_credentials: Mapping[str, InjectedCredentialSpec],
    secrets: Mapping[str, str],
) -> dict[str, list[dict[str, str]]]:
    credentials: dict[str, list[dict[str, str]]] = {}
    for name, credential in injected_credentials.items():
        if name not in secrets:
            raise SystemExit(f"{ERROR_PREFIX} no secret was received for {name}")
        secret = secrets[name]
        for host, entries in credential.hosts.items():
            credentials[host] = [_build_proxy_credential(entry, secret) for entry in entries]
    return credentials


def _build_proxy_credential(entry: CredentialHostSpec, secret: str) -> dict[str, str]:
    match entry.scheme:
        case "bearer":
            return {"header": "Authorization", "value": f"Bearer {secret}"}
        case "basic":
            pair = f"{entry.username}:{secret}".encode("utf-8")
            return {
                "header": "Authorization",
                "value": f"Basic {base64.b64encode(pair).decode('ascii')}",
            }
        case "header":
            assert entry.header is not None
            return {"header": entry.header, "value": secret}
        case "aws-sigv4":
            # The proxy re-signs the request with the secret instead of setting a header.
            return {"scheme": "aws-sigv4", "header": "", "value": secret}
        case _:
            assert_never(entry.scheme)
