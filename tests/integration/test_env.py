from pathlib import Path

from harness.build import BuildSandbox
from harness.launch import Launch


def test_every_unresolvable_value_is_reported_by_attribute(
    build_sandbox: BuildSandbox, launch: Launch, sessions_root: Path
) -> None:
    binary = build_sandbox("env-unresolved")

    result = launch(binary, "true", env={"SANDBOX_TEST_RESOLVED": "resolved-value"})

    assert result.returncode == 1
    assert "[ERROR][agent-sandbox.nix] could not resolve these env and injectedCredentials values:" in result.stderr
    assert 'ENV_MISSING_ONE = "$SANDBOX_TEST_MISSING_ONE"' in result.stderr
    assert 'ENV_MISSING_TWO = "$SANDBOX_TEST_MISSING_TWO"' in result.stderr
    assert "unbound variable" not in result.stderr
    assert "sandboxed-bash-env" not in result.stderr
    assert list(sessions_root.iterdir()) == []


def test_java_options_are_added_after_the_declared_ones(
    build_sandbox: BuildSandbox, launch: Launch
) -> None:
    binary = build_sandbox("java-proxy-integration")

    result = launch(binary, 'printf "%s\\n" "$MAVEN_ARGS" "$JAVA_TOOL_OPTIONS"')

    assert result.returncode == 0, result.stderr
    maven_args, java_tool_options = result.stdout.splitlines()
    assert maven_args == (
        "-Duser.setting=true "
        "-Daether.connector.http.useSystemProperties=true "
        "-Daether.transport.apache.useSystemProperties=true"
    )
    assert java_tool_options.startswith("-Djavax.net.ssl.trustStore=")


def test_resolved_values_arrive_with_quoting_intact(
    build_sandbox: BuildSandbox, launch: Launch
) -> None:
    binary = build_sandbox("env-unresolved")

    result = launch(
        binary,
        'printf "%s|%s|%s" "$ENV_RESOLVED" "$ENV_SPACED" "$ENV_MISSING_ONE"',
        env={
            "SANDBOX_TEST_RESOLVED": "resolved-value",
            "SANDBOX_TEST_MISSING_ONE": "one",
            "SANDBOX_TEST_MISSING_TWO": "two",
        },
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "resolved-value|a b  c|one"
