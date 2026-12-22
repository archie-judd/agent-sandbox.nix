# The artifact filenames are a contract with launch.sh, which finds what it
# needs by name.

ARGV_BEFORE_ENV = "argv-before-env"
ARGV_AFTER_ENV = "argv-after-env"
APPEND_ENV = "append-env"
BWRAP_ARGS = "bwrap.args"
NETWORK = "network.json"
SEATBELT_PROFILE = "seatbelt.sb"
SECCOMP_FILTER = "seccomp.bpf"
# Where apply_network_rules leaves the filter open, and the number compute.py
# writes after --seccomp; the two sides never meet in one process.
SECCOMP_FD = 9
SECRETS_FD = 3
PASSWD = "passwd"
CA_BUNDLE = "ca-bundle.pem"
CA_CERT = "ca-cert.pem"
NSS_DB = "nssdb"
FIREFOX_POLICIES = "firefox-policies.json"
JAVA_TRUSTSTORE = "java-truststore.p12"
# Fixed rather than the session directory's own, so nothing inside the sandbox
# learns where that is.
SANDBOX_CA_CERT = "/tmp/sandbox-ca-cert.pem"
SANDBOX_JAVA_TRUSTSTORE = "/tmp/sandbox-java-truststore.p12"
PROXY_PID = "proxy.pid"
CREDENTIAL_REFRESHER_PID = "credential-refresher.pid"
PROXY_LOG = "proxy.log"
LAUNCH_LOG = "launch.log"
CLEANUP = "cleanup"
CLEANUP_IF_EMPTY = "cleanup-if-empty"
LAUNCH_PID = "launch.pid"
DECLARED_ENV = "declared-env"
DECLARED_ENV_DIR = "env"

PROXY_LISTEN_HOST = "127.0.0.1"
# The proxy runs on the host, so it refuses every loopback address: honouring
# one would reach host services allowedHostPorts exists to gate. A client that
# obeys HTTP_PROXY would hand it those requests anyway and get a 403, never
# taking the direct path allowedHostPorts opened. These send it there instead.
NO_PROXY_HOSTS = "localhost,127.0.0.1,::1"
PROXY_STARTUP_TIMEOUT_SECONDS = 5.0
SESSION_RETENTION = 25

INFO_PREFIX = "[INFO][agent-sandbox.nix]"
WARN_PREFIX = "[WARN][agent-sandbox.nix]"
ERROR_PREFIX = "[ERROR][agent-sandbox.nix]"
ISSUES_URL = "https://github.com/archie-judd/agent-sandbox.nix/issues"
