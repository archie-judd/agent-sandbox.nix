#!@bash@
# Pinned interpreter: macOS ships bash 3.2, which has no mapfile, so
# `/usr/bin/env bash` would silently assemble an empty command line.
# shellcheck shell=bash
#
# No `set -e`: the last command is the sandbox, and its exit status is the
# status of this script.
set -uo pipefail

DECLARED_ENV=()
DECLARED_SECRETS=()
APPEND_ENV=()
UNRESOLVED=()

# The declared env values and secrets are runtime shell expressions; they
# expand here (a refreshSeconds secret expands again later, in
# launcher.refresh_credentials). The env values are written below, 0600, and sourced inside the
# sandbox, so they never appear in argv. They never enter Python; the secrets
# pass through it, on a separate descriptor, to reach the proxy. The
# expansion runs inside a command substitution so that `set -u` on an unset variable kills only the subshell,
# letting every failure be collected and reported against its env attribute.
declare_env() {
  local name=$1 expression=$2 value
  if value=$(eval "printf '%s' $expression" 2>/dev/null); then
    DECLARED_ENV+=("$name=$value")
  else
    UNRESOLVED+=("$name = $expression")
  fi
}

declare_secret() {
  local name=$1 expression=$2 value
  if value=$(eval "printf '%s' $expression" 2>/dev/null); then
    DECLARED_SECRETS+=("$name=$value")
  else
    UNRESOLVED+=("injectedCredentials.$name.secret = $expression")
  fi
}

append_env() {
  local entry name value index existing
  for entry in "${APPEND_ENV[@]}"; do
    name=${entry%%=*}
    value=${entry#*=}
    for index in "${!DECLARED_ENV[@]}"; do
      if [[ ${DECLARED_ENV[$index]} == "$name="* ]]; then
        existing=${DECLARED_ENV[$index]#*=}
        DECLARED_ENV[index]="$name=$existing${existing:+ }$value"
        continue 2
      fi
    done
    DECLARED_ENV+=("$entry")
  done
}

# shellcheck source=/dev/null
source "@envFragment@"

if ((${#UNRESOLVED[@]})); then
  {
    echo "@errorPrefix@ could not resolve these env and injectedCredentials values:"
    echo
    for entry in "${UNRESOLVED[@]}"; do
      echo "  $entry"
    done
    echo
    echo "Each value is a shell expression evaluated at launch; anything it"
    echo "references must be set in the shell you launch from."
  } >&2
  exit 1
fi

# bash sets PWD but does not export it, and the default workspaceDir is
# "$PWD". An undefined variable is fatal in the launcher's expansion, so
# without this anything exec'ing the wrapper with a clean environment would
# break the default configuration rather than an unusual one.
export PWD

# Exported so the entry point inside pasta's namespace inherits it too;
# `env -i` clears it before bubblewrap.
export PYTHONPATH=@launcher@

if ! SESSION_DIR=$(
  "@python@" -P -s -S -m launcher.prepare "@spec@" 3< <(
    if ((${#DECLARED_SECRETS[@]})); then
      printf '%s\0' "${DECLARED_SECRETS[@]}"
    fi
  )
); then
  exit 1
fi

# This shell does not exec, so it is the sandbox's parent until the session
# ends; its pid is how a later launch's prune tells a finished session from a
# running one.
echo $$ >"$SESSION_DIR/launch.pid"

# Armed only now: before this point there is no session to clean up, and
# prepare tears down its own failures. $? is captured first because it is the
# sandbox's exit status, and every command in the trap body overwrites it.
trap 'STATUS=$?; "@python@" -P -s -S -m launcher.cleanup "$SESSION_DIR" "$STATUS"' EXIT

mapfile -d '' ARGV_BEFORE_ENV <"$SESSION_DIR/argv-before-env"
mapfile -d '' ARGV_AFTER_ENV <"$SESSION_DIR/argv-after-env"
mapfile -d '' APPEND_ENV <"$SESSION_DIR/append-env"
append_env

(
  umask 077
  {
    for entry in "${DECLARED_ENV[@]}"; do
      name=${entry%%=*}
      value=${entry#*=}
      printf 'export %s=%q\n' "$name" "$value"
    done
  } >"$SESSION_DIR/env/declared-env"
)

# Launch a subshell so we don't need to cd in the main process, which tmux uses to determine its current working directory. It would show "/" instead of the launch dir, which is confusing.
(cd / && exec "${ARGV_BEFORE_ENV[@]}" "${ARGV_AFTER_ENV[@]}" "$@")
