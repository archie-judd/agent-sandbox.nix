# agent-sandbox.nix

Declarative sandboxing for AI agents on Linux and macOS.

Stop your agents in YOLO mode from deleting your $HOME, force pushing to main, or publishing your ssh keys on reddit. The sandbox works with any CLI-based AI agent. The repository provides templates for common agent CLIs.

The sandbox uses [bubblewrap](https://github.com/containers/bubblewrap) on Linux and sandbox-exec on macOS.

See [Security](#security) for the threat model and the known limits.

## What the sandbox allows

- **Project directory**: read/write access to the directory you launch the agent from, or to a fixed directory you set with `workspaceDir`.
- **Declared state**: read/write access to anything you list in `rwDirs` / `rwFiles`, or read-only access through `roDirs` / `roFiles`.
- **Allowed packages**: the binaries you list in `allowedPackages` are on the agent's PATH, together with `bash` and `cacert`.
- **Network filtering**: open by default. Optionally filtered to `allowedDomains`. Ports are closed by default, but may be optionally exposed or connected to.
- **Environment**: environment restricted to declared environment variables.
- **Git**: git commands, including when launched within a worktree.
- **Nix**: disabled by default. You can let the agent run nix commands.

Everything else is denied. Only changes to the project directory and declared rwDirs/files are persisted - the agent's home directory and anything else it writes are discarded upon exit.

## Contents

<!-- vim-markdown-toc GFM -->

* [Quick start](#quick-start)
    * [Templates](#templates)
    * [Agent notes](#agent-notes)
* [Arguments](#arguments)
* [NixOS, Nix Darwin, or Home Manager](#nixos-nix-darwin-or-home-manager)
* [Network restrictions](#network-restrictions)
    * [Domain and internet access](#domain-and-internet-access)
        * [Path rules](#path-rules)
    * [Host ports](#host-ports)
    * [Published ports](#published-ports)
* [UNIX-domain sockets](#unix-domain-sockets)
* [Authentication](#authentication)
    * [Declaring credentials](#declaring-credentials)
    * [Injected credentials (recommended)](#injected-credentials-recommended)
        * [AWS (`aws-sigv4`)](#aws-aws-sigv4)
    * [Credential files via `rwDirs`](#credential-files-via-rwdirs)
* [Git](#git)
    * [Setting your git identity](#setting-your-git-identity)
    * [What the sandbox exposes](#what-the-sandbox-exposes)
    * [Remote access (push / pull / fetch)](#remote-access-push--pull--fetch)
    * [Read-only paths in the git directory](#read-only-paths-in-the-git-directory)
    * [Disabling git](#disabling-git)
* [Masked paths](#masked-paths)
* [Using Nix inside the sandbox](#using-nix-inside-the-sandbox)
* [Using headless browsers inside the sandbox](#using-headless-browsers-inside-the-sandbox)
    * [Sandbox configuration](#sandbox-configuration)
    * [Driver configuration](#driver-configuration)
* [Troubleshooting](#troubleshooting)
    * [Session directories](#session-directories)
    * [Probe the sandbox interactively](#probe-the-sandbox-interactively)
    * [Deriving a network allowlist](#deriving-a-network-allowlist)
    * [macOS: system denial log](#macos-system-denial-log)
    * [macOS: gh and other Go tools](#macos-gh-and-other-go-tools)
* [Security](#security)
    * [What it protects against](#what-it-protects-against)
    * [What it doesn't protect against](#what-it-doesnt-protect-against)
    * [Linux vs macOS](#linux-vs-macos)
    * [Is this the right tool for me?](#is-this-the-right-tool-for-me)
* [Limitations](#limitations)
* [Similar projects](#similar-projects)

<!-- vim-markdown-toc -->

## Quick start

To get started quickly, use a flake template. If you do not use flakes, [`shells/claude.shell.nix`](shells/claude.shell.nix) is the same setup written as a plain `shell.nix`. The rest of [`shells/`](shells/) holds worked examples for narrower setups, linked from the sections they illustrate.

### Templates

The following flake templates are provided for quick setup:

| Template | Agent | Wrapped binary |
| --- | --- | --- |
| `antigravity` | Antigravity CLI | `agy-sandboxed` |
| `claude` | Claude Code | `claude-sandboxed` |
| `codex` | Codex | `codex-sandboxed` |
| `copilot` | GitHub Copilot CLI | `copilot-sandboxed` |
| `gemini` | Gemini | `gemini-sandboxed` |
| `opencode` | OpenCode | `opencode-sandboxed` |
| `pi` | Pi | `pi-sandboxed` |

To initialize a template in your project directory:

```bash
nix flake init -t github:archie-judd/agent-sandbox.nix#<template>
```

The command creates a `flake.nix` in your project. Edit the file for your needs, and export your access token. Then enter the dev shell and run your wrapped binary:

```bash
nix develop
claude-sandboxed
```

To keep the original command name as the alias, change the `outName` value, for example to `"claude"`.

If your preferred agent does not have a template, please adapt one to your needs and consider contributing it to the repository!

1. Copy the closest template.
1. Adjust `pkg`, `binName`, `outName`, `allowedDomains` and the `rwDirs` the agent needs for its config and cache.
1. Register it under `templates` in [`flake.nix`](flake.nix).
1. Open a pull request.

### Agent notes

Most agents need nothing beyond their template. This table details agent-specific gotchas.

| Agent | Note |
| --- | --- |
| Claude Code | Set `CLAUDE_CONFIG_DIR` to the `rwDir` that holds Claude's state, rather than declaring `~/.claude.json` as an `rwFile`. See the note below the table. |
| Codex | Codex sandboxes itself, and the two sandboxes cannot nest. Run `codex-sandboxed -s danger-full-access` and let this sandbox do the work. Without it, every command fails with `Failed to create unified exec process: Operation not permitted`. |
| OpenCode | On macOS, the server and the TUI must run as separate sandboxed processes on a pinned port. See the note below the table. |

<details>
<summary><strong>Why set <code>CLAUDE_CONFIG_DIR</code> and not add <code>~/.claude.json</code> as a <code>rwFile</code>?</strong></summary>
<br>

Set `CLAUDE_CONFIG_DIR` to `$HOME/.claude`, so that Claude writes `~/.claude.json` inside the read/write `rwDir`. If you add `~/.claude.json` as a `rwFile` instead, Claude writes temporary files to the ephemeral home root when it updates its configuration. Claude then tries to rename these files to `~/.claude.json`. The rename can fail, or behave in an unexpected way, because the temporary files land outside every declared `rwDir` and `rwFile`. This can sometimes corrupt the `~/.claude.json` file.
<br>
<br>

> **Note:** If you also run Claude outside the sandbox, set `CLAUDE_CONFIG_DIR=$HOME/.claude` globally too. Otherwise the two use different config locations and diverge.

</details>

<details>
<summary><strong>OpenCode on macOS: run the server and the TUI separately</strong></summary>
<br>

OpenCode's TUI talks to its server over localhost. On macOS the sandbox shares localhost with the host (see [Linux vs macOS](#linux-vs-macos)), so the server's random port cannot be granted, and OpenCode exits with `Standalone server exited before reporting readiness`.

Pin a port instead, grant it in both directions, and pass a password through:

```nix
publishedPorts = [ 49376 ];
allowedHostPorts = [ 49376 ];
env.OPENCODE_PASSWORD = "$OPENCODE_PASSWORD";
```

Then start the server and the TUI in separate terminals, with the same `OPENCODE_PASSWORD`:

```bash
opencode-sandboxed serve --port 49376
opencode-sandboxed --server http://127.0.0.1:49376
```

- The agent's tools run in the server, so start the server from the project directory.
- If the server reports that the port is in use, do not start the TUI. Another process holds the port, and the TUI would connect to it.
- Do not use OpenCode's service mode or its port, 49374. An unsandboxed `opencode` may already be listening there, and the agent's tools would then run outside the sandbox.

</details>

## Arguments

`mkSandbox`, the library's entrypoint, accepts the following arguments:

| Argument | Required | Description |
|---|---|---|
| `pkg` | yes | Package that contains the binary to wrap |
| `binName` | yes | Name of the binary inside `pkg/bin/` |
| `outName` | yes | Name of the wrapped binary, and the command that runs it |
| `allowedPackages` | yes | Packages the agent can execute and build against |
| `workspaceDir` | no | Where the agent works, and what it can read and write. Defaults to `"$PWD"`: the directory you launch from. Set an absolute path to use the same directory every time, wherever you run the command. |
| `rwDirs` | no | Directories the agent can read and write (for example `~/.config/claude`, or a package manager's cache: see [`shells/claude-uv.shell.nix`](shells/claude-uv.shell.nix)) |
| `rwFiles` | no | Individual files the agent can read and write |
| `roDirs` | no | Directories the agent can read but not write (for example signed binaries, reference source trees, secret stores) |
| `roFiles` | no | Individual files the agent can read but not write (for example `~/.config/git/config` for the git identity, see [Setting your git identity](#setting-your-git-identity) |
| `maskedDirs` | no | Directories inside an exposed path that the agent cannot read or write (for example `"$PWD/secrets"`). See [Masked paths](#masked-paths). |
| `maskedFiles` | no | Files inside an exposed path that the agent cannot read or write (for example `"$PWD/.env"`). See [Masked paths](#masked-paths). |
| `symlinkScanExcludes` | no | Directories to skip during the Nix store symlink scan. Accepts directory names at any depth or exact absolute paths, such as `[ "node_modules" "$HOME/.cache/uv" ]`. Defaults to `[ ]`. |
| `env` | no | Additional environment variables, as an attrset |
| `injectedCredentials` | no | Tokens the proxy adds to requests, so the agent never sees them. Requires `allowedDomains`. See [Injected credentials](#injected-credentials-recommended). |
| `allowedDomains` | no | Limits the domains the sandbox can reach. Leave it unset for open internet. Accepts a list of domains (all methods allowed), or an attrset that maps each domain to `"*"` or to a list of HTTP methods. A domain may carry an explicit port, such as `"ollama.lan:11434"`. `[ ]` blocks all internet access. See [Domain and internet access](#domain-and-internet-access). |
| `allowUnixSockets` | no | If `true`, the agent can create and connect to UNIX-domain (AF_UNIX) sockets. It can connect in directories it can read, and bind in directories it can write. Defaults to `false`. See [UNIX-domain sockets](#unix-domain-sockets). |
| `allowedHostPorts` | no | Host-local TCP ports the sandbox can reach. Defaults to `[ ]`. Set it to `null` to allow all host-local TCP ports. Otherwise, entries must be integers from `1` to `65535`. |
| `publishedPorts` | no | Host TCP ports forwarded INTO the sandbox, so services the agent runs are reachable from outside. Defaults to `[ ]`. Entries are an integer port (bound to `127.0.0.1`) or `{ port = <int>; bindAddr = "<ipv4>"; }`. There is no `null` form. See [Published ports](#published-ports). |
| `allowNix` | no | If `true`, the sandbox exposes the host's `nix-daemon` socket and the full Nix store. The agent can then run `nix build`, `nix run`, `nix develop`, and similar commands. The sandbox adds `pkgs.nix` to PATH. Requires `allowUnixSockets = true` and a running `nix-daemon`. The launch is refused if you are one of the daemon's `trusted-users`, and asks for confirmation if the daemon does not sandbox its builds. Defaults to `false`. See [Using Nix inside the sandbox](#using-nix-inside-the-sandbox). |
| `allowHeadlessBrowsers` | no | Headless browser engines for the sandbox to accommodate: `"chromium"` (Google Chrome and Chromium) and `"firefox"`. Defaults to `[ ]`. On Linux, requires `allowUnixSockets = true`. See [Using headless browsers inside the sandbox](#using-headless-browsers-inside-the-sandbox). |
| `javaProxyIntegration` | no | If `true`, Java and Maven trust the proxy and send their requests through it. Defaults to `false`. Requires `allowedDomains`, and OpenSSL 3.4 or newer in `pkgs` (nixpkgs 25.05 or newer). See [Domain and internet access](#domain-and-internet-access). |

Symlinks into the Nix store keep working inside the sandbox: the launcher exposes their targets read-only. It looks for them at any depth in `rwDirs` and `roDirs`, but only at the top level of the workspace. It warns about symlinks that point anywhere else.

The scan runs at every launch, so large trees such as `node_modules` slow every launch down. Set `symlinkScanExcludes = [ "node_modules" "$HOME/.cache/uv" ];` to skip them. Exclusions also apply to declared scan roots and the workspace root. Matching symlinks are still resolved. Absolute paths match after resolving symlinked parents. Relative paths containing `/` and glob patterns are not supported. Skipped trees remain accessible, but their symlinks may not work if their store targets are not already exposed.

The library also exports `commonTools`, a list of standard CLI tools. See [`default.nix`](default.nix) for the full list.

A minimal example. The arguments are the same for a flake and for a `shell.nix`:

```nix
mkSandbox {
  pkg = pkgs.claude-code;
  binName = "claude";
  outName = "claude-sandboxed";
  allowedPackages = commonTools; # or e.g. commonTools ++ [ pkgs.nodejs ]
  rwDirs = [ "$HOME/.claude" ];
  roFiles = [ "$HOME/.config/git/config" ];
  env = {
    CLAUDE_CODE_OAUTH_TOKEN = "$CLAUDE_CODE_OAUTH_TOKEN";
    CLAUDE_CONFIG_DIR = "$HOME/.claude";
  };
  allowedDomains = {
    "anthropic.com" = "*";
    "claude.com" = "*";
    "github.com" = ["GET" "HEAD"];
    "githubusercontent.com" = ["GET" "HEAD"];
  };
}
```

Why the example sets `CLAUDE_CONFIG_DIR` is explained in [Agent notes](#agent-notes).

## NixOS, Nix Darwin, or Home Manager

A template dev shell configures the sandbox per project. To have one sandboxed agent everywhere instead, build the wrapper in your NixOS, Nix Darwin or Home Manager configuration and install it into your profile. The sandbox scopes itself to the directory you launch it in, so a single wrapper serves every project. The tradeoff is one configuration for all of them: `rwDirs`, `allowedPackages` and `allowedDomains` no longer vary by project.

Add the flake as an input:

```nix
inputs.agent-sandbox.url = "github:archie-judd/agent-sandbox.nix";
```

Pass `inputs` to your modules (`specialArgs` for NixOS and Nix Darwin, `extraSpecialArgs` for Home Manager), then build the wrapper and install it:

```nix
{ pkgs, inputs, ... }:
let
  mkSandbox = inputs.agent-sandbox.lib.${pkgs.system}.mkSandbox;
  commonTools = inputs.agent-sandbox.lib.${pkgs.system}.commonTools;
  claude-sandboxed = mkSandbox {
    pkg = pkgs.claude-code;
    binName = "claude";
    outName = "claude-sandboxed";
    allowedPackages = commonTools;
    rwDirs = [ "$HOME/.claude" ];
    roFiles = [ "$HOME/.config/git/config" ];
    env = {
      CLAUDE_CODE_OAUTH_TOKEN = "$CLAUDE_CODE_OAUTH_TOKEN";
      CLAUDE_CONFIG_DIR = "$HOME/.claude";
    };
  };
in
{
  home.packages = [ claude-sandboxed ];
}
```

On NixOS and Nix Darwin, use `environment.systemPackages` in place of `home.packages`. See [Arguments](#arguments) for the full argument list.

Values in `env` are shell expressions that expand when the wrapper launches, so `$CLAUDE_CODE_OAUTH_TOKEN` has to be set in the shell you run `claude-sandboxed` from. There is no dev shell to set it here, so export it from your shell profile, or read the secret at runtime as described in [Declaring credentials](#declaring-credentials).

## Network restrictions

The sandbox controls network access with three independent settings. `allowedDomains` controls outbound internet access. `allowedHostPorts` controls access to host-local TCP services, such as databases and dev servers. `publishedPorts` controls which sandbox-hosted TCP services are reachable from outside.

By default, internet access is open, all host-local services are blocked, and nothing inside the sandbox is reachable from outside.

### Domain and internet access

To restrict internet access, set `allowedDomains`, which routes HTTP and HTTPS traffic through a filtering proxy. The sandbox can then reach only the domains you list. Leave it unset for open internet, or set it to `[ ]` to block all internet access.

`allowedDomains` accepts two formats:

- Attrset (recommended): map each domain to `"*"` (all HTTP methods allowed) or to a list of permitted methods (for example `[ "GET" "HEAD" ]`).
- List: `[ "anthropic.com" "sentry.io" ]`. This allows all methods for each domain.

In the attrset, a key may include a path, for example `"api.github.com/graphql" = [ "POST" ];`. See [Path rules](#path-rules).

Domains must be ASCII. Write an internationalized domain in its punycode form (`xn--...`): the proxy refuses a request whose host is not ASCII, and logs a warning at startup for an allowlist entry that is not, since such an entry can never match.

The sandbox matches domains by suffix, so `"anthropic.com"` also matches all `*.anthropic.com` subdomains. One entry decides each request, and entries never combine: the exact domain, else the longest matching suffix, else `"*"`, else blocked. So in `{ "github.com" = [ "GET" "HEAD" "POST" ]; "*" = [ "GET" "HEAD" ]; }`, `github.com` matches its own entry and may POST, while every other domain on the internet gets GET and HEAD.

A key without a port allows only 443 for HTTPS and 80 for HTTP. To reach a service on another port, put the port in the key, as in `"ollama.lan:11434" = [ "GET" "POST" ];`. That key then allows only that port, for both HTTP and HTTPS, with the same suffix, method and path rules. The `"*"` entry never grants a non-default port. Loopback and link-local addresses are still refused.

To route everything through the proxy and allow everything, use `{ "*" = "*"; }`. This is useful for [deriving a network allowlist](deriving-a-network-allowlist), but it is not a restriction. The proxy warns at startup when a `"*"` entry is present, naming what it permits.

WebSocket connections are permitted only to a domain whose policy is `"*"`.

Set `javaProxyIntegration = true` for Java and Maven to reach `allowedDomains`: the sandbox sets `JAVA_TOOL_OPTIONS` and `MAVEN_ARGS`. Without it, Java does not trust the proxy and its TLS connections fail. If `env` sets either, the sandbox's options come after yours, so yours cannot change the proxy or trust store.

#### Path rules

Add a path to a key to give part of a domain its own policy:

```nix
allowedDomains = {
  "api.github.com" = [ "GET" "HEAD" ];
  "api.github.com/graphql" = [ "POST" ];
};
```

Here `GET` and `HEAD` work everywhere on `api.github.com`, and `POST` works only on `/graphql`. A path rule replaces the domain's policy for that path, so `GET /graphql` is blocked.

- `/graphql` covers `/graphql/x` but not `/graphqlfoo`. The longest matching path wins.
- A request that matches no path rule gets the domain's policy without a path. If the domain has only path rules, any other path is denied, unless a shorter domain entry matches. For example, with `"github.com"` and `"api.github.com/graphql"` listed, `api.github.com/user` uses the `github.com` policy. With only `"api.github.com/graphql"` listed, it is denied.
- Paths are case-sensitive. A server that ignores case can serve a path the rule did not match.

The proxy logs allowed and denied requests to `proxy.log` in the sandbox's [session directory](#session-directories). An allow is logged as `allowed: GET api.github.com/graphql`, once for each method, host and path, to reduce noise. A denial is logged on every request, as `blocked: GET api.github.com/user (path not allowed)`. The reason is `domain not allowed`, `path not allowed` or `method not allowed`. The log leaves out the query string.

### Host ports

Host-local services (databases, dev servers, the SSH agent, the Docker socket, and similar) are blocked by default. Use `allowedHostPorts` to permit access to specific ports:

```nix
allowedHostPorts = [ 3000 5432 ];
```

Set `allowedHostPorts = null;` to allow all host-local TCP ports.

For a worked example, see [`shells/opencode-ollama.shell.nix`](shells/opencode-ollama.shell.nix), where the agent has no internet access at all and reaches only Ollama running on the host.

On macOS, a service started inside the sandbox also needs its port listed here, because `sandbox-exec` shares localhost with the host and cannot tell the two apart. See [Linux vs macOS](#linux-vs-macos).

### Published ports

Sometimes something outside the sandbox must call INTO it. For example, an integration-test suite that hosts a callback server needs this, and so does a dev server you want to open in the host browser. Declare the ports with `publishedPorts`:

```nix
publishedPorts = [
  3000                                      # host 127.0.0.1:3000 → sandbox :3000
  { port = 8000; bindAddr = "0.0.0.0"; }    # reachable from anything that can reach the host
];
```

The default `bindAddr` is `127.0.0.1` which is reachable from host processes only. A wider address exposes whatever the agent runs on that port to everything that can reach that address. Use the narrowest `bindAddr` that serves the caller.

For a worked example, see [`shells/claude-docker-playwright.shell.nix`](shells/claude-docker-playwright.shell.nix), where a docker container on the host reaches a dev server running in the sandbox.

## UNIX-domain sockets

UNIX-domain sockets are denied by default, because a sandboxed process could use host sockets to reach your SSH agent or other per-user services. Set `allowUnixSockets = true` to permit them. Build tools that communicate over a domain socket (sbt/BSP, metals, nailgun) need this setting.

Socket access then follows the filesystem grants on both platforms. In paths the agent can write (the project directory and `rwDirs`), the agent can create sockets and connect to them. In read-only paths (`roDirs`, `roFiles`, and the repository root when you launch from a subdirectory), the agent can only connect.

`allowNix = true` requires `allowUnixSockets = true`, because the agent reaches the nix daemon over a UNIX-domain socket.

## Authentication

The sandbox masks `$HOME`, so agents cannot reach your system keychain, browser sessions, or SSH keys. A launch from your home directory is the exception, and exposes all of it. Interactive login flows (for example `claude /login` and `gh auth login`) may not work inside the sandbox.

### Declaring credentials

There are two ways to give the agent a token:

- `env` sets the token as an environment variable in the sandbox. It is the simplest option and works with every client. The agent can read the token.
- `injectedCredentials` gives the token to the proxy, which adds it to requests to the hosts you list. The sandbox sees only a placeholder. The agent can use the token through the proxy, but cannot read it. See [Injected credentials](#injected-credentials-recommended).

Either way, write a shell expression, not the token itself. The wrapper evaluates it at launch, before the sandbox starts, so the token never enters the Nix store. The expression can read an environment variable you export in the shell you launch from, e.g.:

In your shell or shell config file:

```
export CLAUDE_CODE_OAUTH_TOKEN="<your_token_here>"
export GITHUB_TOKEN="<your_token_here>"
```

And then in your agent-sandbox.nix config:

```nix
env = {
  CLAUDE_CODE_OAUTH_TOKEN = "$CLAUDE_CODE_OAUTH_TOKEN";
  GITHUB_TOKEN = "$GITHUB_TOKEN";
};
```

Or it can run a command that reads the token from a file, for example one that sops decrypts:

```nix
env.GITHUB_TOKEN = "$(${pkgs.coreutils}/bin/cat /run/secrets/github-token)";
```

The command runs on the host before the sandbox starts, so the sandbox does not need access to the file. Leave it out of `roFiles` and `roDirs`, or the agent can read the token there.

`injectedCredentials` takes the same expression in `secret`.

### Injected credentials (recommended)

```nix
injectedCredentials = {
  CLAUDE_CODE_OAUTH_TOKEN = {
    secret = "$CLAUDE_CODE_OAUTH_TOKEN";
    placeholder = "sk-ant-oat01-dummy";
    hosts = {
      "api.anthropic.com" = { scheme = "bearer"; };
    };
  };
  GH_TOKEN = {
    secret = "$(${pkgs.coreutils}/bin/cat /run/secrets/github-token)";
    placeholder = "dummy";
    hosts = {
      "api.github.com" = { scheme = "bearer"; };
      "github.com" = { scheme = "basic"; username = "x-access-token"; };
    };
  };
  GITLAB_TOKEN = {
    secret = "$GITLAB_TOKEN";
    placeholder = "dummy";
    hosts = {
      "gitlab.example.com" = { scheme = "header"; header = "PRIVATE-TOKEN"; };
    };
  };
};
```

- The key is the env var the sandbox sees. It holds `placeholder`. Clients like `gh` refuse to send requests without a token, so the placeholder must be one they accept. Claude Code's needs the `sk-ant-oat01-` prefix.
- `secret` is a shell expression evaluated at launch. See [Declaring credentials](#declaring-credentials).
- `scheme` sets the header: `bearer` sends `Authorization: Bearer <token>`, `basic` sends `Authorization: Basic` with `username`, and `header` sends the raw token in the header you name. `aws-sigv4` re-signs AWS requests instead, see [AWS](#aws-aws-sigv4).
- A host can take a list of schemes, and the proxy sets each header. Use this when a client sends the token in different headers to the same host, as Pi does with OpenRouter: `"openrouter.ai" = [ { scheme = "bearer"; } { scheme = "header"; header = "x-api-key"; } ];`. The list must not include `aws-sigv4` or set the same header twice.
- Hosts match exactly, not by subdomain. A `*` label matches any one label, so `"s3.*.amazonaws.com"` covers every region but not `my-bucket.s3.eu-west-2.amazonaws.com`. A `*` sends the credential to every host it matches, so keep it to labels you trust, such as an AWS region. Each host must be allowed by `allowedDomains`, and no two hosts may match the same host, across all credentials.
- The proxy overwrites the header on every request to a listed host, whatever the client sent.

The agent can still use the token through the proxy for as long as the session runs. Injection stops the token itself from leaving the sandbox. It works only with static tokens, such as a `claude setup-token` token or a personal access token. A token the client refreshes itself sends the real credential in the request body, which the proxy does not touch.

#### AWS (`aws-sigv4`)

AWS signs each request with the secret access key, so a header cannot carry it. With `scheme = "aws-sigv4"` the client signs with the placeholder, and the proxy replaces the signature with one made from the real secret.

```nix
env.AWS_ACCESS_KEY_ID = "$AWS_ACCESS_KEY_ID";
injectedCredentials.AWS_SECRET_ACCESS_KEY = {
  secret = "$AWS_SECRET_ACCESS_KEY";
  placeholder = "dummy";
  hosts."s3.*.amazonaws.com" = { scheme = "aws-sigv4"; };
};
```

- The access key ID and any `AWS_SESSION_TOKEN` are not secret, so they go in through `env`.
- List every endpoint the agent calls, such as `"sts.*.amazonaws.com"`.
- Run `export AWS_CA_BUNDLE=$SSL_CERT_FILE` inside the sandbox before using the AWS CLI. Otherwise it rejects the proxy's certificate.
- Presigned URLs fail, because they carry the placeholder's signature.
- Signed-chunk uploads fail with a 400. Use unsigned payload chunks or single-part uploads.
- SigV4a, used by multi-region access points, fails with a 400.

### Credential files via `rwDirs`

If your agent stores credentials in files (Claude Code uses `~/.claude/`), run the login flow outside the sandbox first. Then expose the credential directory with `rwDirs`. The sandboxed agent reads the cached credentials.

<details>
<summary><strong>On macOS you will need to export the credentials from the Keychain first</strong></summary>

On macOS, Claude Code stores credentials in the system Keychain, not in files. The sandbox cannot read the Keychain, so the environment variable method above is the simplest option.

If you cannot use an environment variable token, you can export the Keychain credentials to a file that the sandbox can read:

```bash
# Log in outside the sandbox first
claude /login
```

```bash
# Then export credentials from Keychain to a file the sandbox can read
security dump-keychain 2>&1 \
  | grep -o 'Claude Code-credentials[^"]*' \
  | sort -u \
  | while read entry; do
      security find-generic-password -a "$USER" -s "$entry" -w 2>/dev/null
    done \
  | python3 -c "
import sys, json
most_recent = None
for line in sys.stdin:
    try:
        creds = json.loads(line.strip())
        exp = creds.get('claudeAiOauth', {}).get('expiresAt', 0)
        if most_recent is None or exp > most_recent[1]:
            most_recent = (line.strip(), exp)
    except: pass
if most_recent: print(most_recent[0])
" > ~/.claude/.credentials.json
```

This finds all Claude Code credential entries in the Keychain and exports the entry with the most recent expiry.

Then expose `~/.claude` with `rwDirs`. The sandboxed agent reads credentials from `~/.claude/.credentials.json` when it cannot reach the Keychain.

Note: OAuth access tokens expire. Run the export command again from time to time to refresh the credentials file.

</details>

## Git

Local git operations work with no extra configuration. The agent can switch branches, read history, and commit. A commit needs a declared git identity.

### Setting your git identity

The sandbox masks `$HOME`, so git cannot read your global gitconfig, and `user.name` and `user.email` are unset. If you declare no identity, `git commit` fails loudly (`fatal: ... auto-detection is disabled`).

You can declare a git identity in one of two ways:

- **Bind your host gitconfig read-only with `roFiles`** (recommended). Set your identity on the host (`git config --global user.name "..."; git config --global user.email "..."`), then add:

  ```nix
      roFiles = [ "$HOME/.config/git/config" ];  # or "$HOME/.gitconfig"
  ```

- **With `env`** (to set a custom identity, or if you cannot bind a host file):

  ```nix
      env = {
        GIT_AUTHOR_NAME = "Your Name";
        GIT_AUTHOR_EMAIL = "you@example.com";
        GIT_COMMITTER_NAME = "Your Name";
        GIT_COMMITTER_EMAIL = "you@example.com";
      };
  ```

### What the sandbox exposes

If there is a repo, the sandbox exposes these paths:

| Path | Access |
|---|---|
| The project directory | read-write |
| The root .git directory | read-write, except the [read-only paths](#read-only-paths-in-the-git-directory) |
| The working tree root | read-only, and only when it is not the project directory |

The working tree root is the root of the tree the project directory is in. It is not the root of the repo above it:

- **Worktrees:** the working tree root is the worktree itself. The sandbox does not expose the main checkout, or any sibling worktree.
- **Submodules:** the working tree root is the submodule itself. The sandbox does not expose the superproject working tree, or the git directory of any other submodule.

When the project directory is a subdirectory of the working tree, readonly access to the whole worktree is required to let git report on files above it. Without it, `git status` and `git diff` report those files as deleted.

### Remote access (push / pull / fetch)

Remote operations need authentication. Use HTTPS remotes rather than SSH remotes. The simplest method to authenticate HTTPS operations is to provide the `GITHUB_TOKEN` environment variable. You can also configure a [git credential helper](https://git-scm.com/doc/credential-helpers) that stores your token for reuse, so that you do not need to pass it through an environment variable.

SSH remotes (for example `git@github.com:...`) do not work by default. The sandbox masks `$HOME`, so the agent cannot read your SSH keys. When you set `allowedDomains`, the proxy handles only HTTP and HTTPS, so it blocks all SSH traffic. To use SSH remotes, expose your SSH directory with `rwDirs` (for example `$HOME/.ssh`), and leave `allowedDomains` unset for open network access. This is not recommended.

### Read-only paths in the git directory

Some paths inside the git directory are read-only inside the sandbox: `hooks/`, `config`, `config.worktree`, `objects/info/alternates`, and the pointer files that record the location of a worktree's or a submodule's git directory. This is a security measure. See [Security](#what-it-protects-against).

The git metadata in `.git/worktrees/` of each worktree outside the project directory is also read-only. The sandbox cannot see those worktrees, so `git worktree prune` would otherwise delete their metadata.

All other paths stay writable, so commits, fetches, branch switches and history reads work as normal. These operations do not work:

- `git config` cannot write to the repo config. Set repo-level config on the host instead.
- `git worktree remove` and `git worktree prune` fail. Run these commands on the host.
- Commands that write to the metadata of a worktree outside the project directory, such as `git gc`, may fail.

### Disabling git

To launch without git, mask the repository's `.git`, in `maskedDirs` or `maskedFiles`; in a worktree it is a file. The agent then has no access to the repository: nothing in the git directory is exposed.

```nix
maskedDirs = [ "$PWD/.git" ];
```

## Masked paths

`maskedDirs` and `maskedFiles` hide paths inside the workspace or another exposed path. Use them for untracked secrets such as `.env`:

```nix
maskedFiles = [ "$PWD/.env" ];
maskedDirs = [ "$PWD/secrets" ];
```

The lists also accept glob patterns and exclusions:

```nix
maskedFiles = [
  "$PWD/.env*"
  "!$PWD/.env.example"
];
```

Rules apply in list order, so the last matching rule wins. A leading `!` removes matching paths from the current to-be-masked set. `maskedFiles` and `maskedDirs` have independent rule ordering.

`*` matches within one path component. A `**` path component matches zero or more directories. Globs and `!` rules must be absolute paths, so write them with `$PWD` or `$HOME`. Globs are searched in the workspace and other exposed paths. Hidden and ignored files are included, but directory symlinks are not followed.

`?` and `[` are unsupported and refuse launch. Use a backslash to escape metacharacters. Nix strings have their own backslash escaping, so this matches a file literally named `*`:

```nix
maskedFiles = [ "$PWD/\\*" ];
```

Mask rules are matched against existing paths at launch, and the resulting mask set lasts for the whole session. Paths created later that match are not masked

On Linux masked files and directories appear empty and read-only. On macOS every access fails with `Operation not permitted`.

- A mask does not hide a file git tracks: the agent can read it from git history. The launcher warns about this, unless [git itself is masked](#disabling-git).
- To stop the agent editing a file it should still read, such as `flake.nix`, use `roFiles` instead.

## Using Nix inside the sandbox

Set `allowNix = true` to let the agent run nix commands inside the sandbox. The sandbox gives the agent access to the host's nix daemon and the full nix store. `pkgs.nix` is added to the agent's PATH, so you do not put it in `allowedPackages`. The agent reaches the daemon over a UNIX-domain socket, so `allowNix = true` requires `allowUnixSockets = true`. See [UNIX-domain sockets](#unix-domain-sockets).

This needs a multi-user nix install with the daemon running. The launcher looks for the daemon socket at `/nix/var/nix/daemon-socket/socket`, or at `$NIX_DAEMON_SOCKET_PATH` when you set it, and refuses the launch if there is no socket there. A single-user install cannot be supported: building without a daemon would need the store bound read-write, which would let the agent rewrite any package the host runs.

The launcher then asks the host two questions about that daemon. Both are about the host's own nix configuration, not this sandbox's, and both are read with `$NIX_CONFIG`, `$NIX_CONF_DIR` and your own `nix.conf` ignored, because the daemon never read them either.

- **Are you a trusted user?** The sandbox keeps your uid, and the daemon authenticates its socket by uid, so an agent that reaches the daemon has whatever trust you have. Nix documents membership of `trusted-users` as ["essentially equivalent to giving that user root access to the system"](https://nix.dev/manual/nix/latest/command-ref/conf-file#conf-trusted-users), because a trusted client can set daemon settings such as `sandbox` and `builders`. The launch is refused, and is refused the same way if the daemon cannot be asked. Remove yourself from `trusted-users`, or launch without `allowNix`.

- **Does the daemon sandbox its builds?** With `sandbox = false` a builder runs outside this sandbox with the build user's access to the host filesystem; with `sandbox = relaxed` a derivation can opt out, and the agent is the one writing the derivations. Either way the launcher warns and asks for confirmation on `/dev/tty`, and refuses when there is no terminal to ask on. `sandbox` defaults to `true` on Linux and `false` everywhere else, so on macOS this asks until you set `sandbox = true` on the host. It is a daemon setting: a client cannot override it, so it has to be set in the host's nix configuration and the daemon restarted.

What you need to configure:

- **Flake CLI features:** the sandbox does not expose your nix config. Bind it with `roFiles = [ "/etc/nix/nix.conf" ]` to inherit your whole config. Alternatively, set `env.NIX_CONFIG = "experimental-features = nix-command flakes"` to enable only the flake CLI.

- **Nix state directories:** the client caches the flake registry and downloaded tarballs in `$HOME/.cache/nix`. It writes registry overrides to `$HOME/.config/nix`. It stores per-user profiles in `$HOME/.local/share/nix`. Add these directories to `rwDirs` if you want that state to persist between launches.

- **Allowed domains:** when you set `allowedDomains`, the nix client itself needs `channels.nixos.org`, `github.com`, `raw.githubusercontent.com`, and `cache.nixos.org` to fetch packages and flakes reliably.

A complete example is at [`shells/claude-nix.shell.nix`](shells/claude-nix.shell.nix).

> **Security note:** `allowNix = true` weakens the security posture of the sandbox. The full Nix store is exposed, and the agent can run any executable in it. `allowedPackages` then limits only what is on `PATH`, not what the agent can execute. The `nix-daemon` runs outside the sandbox, so its own network activity does not obey `allowedDomains`. This activity includes downloads of prebuilt packages from the caches in the daemon's configuration.

## Using headless browsers inside the sandbox

Set `allowHeadlessBrowsers` to let the agent run browser tests against a headless browser inside the sandbox.

| Engine | Browsers | Driver |
| --- | --- | --- |
| `"chromium"` | Google Chrome (`pkgs.google-chrome`) on Linux and macOS. Chromium (`pkgs.chromium`) on Linux: nixpkgs does not build Chromium for macOS. | `pkgs.chromedriver` |
| `"firefox"` | Firefox (`pkgs.firefox`) | `pkgs.geckodriver` |

Other browsers, such as Safari, WebKit, Edge and Brave, are not supported.

Add the browser and its driver to `allowedPackages`. Take both from the same nixpkgs: chromedriver only drives a browser with the same major version.

### Sandbox configuration

- **Linux:** set `allowUnixSockets = true`. Without it, the build fails. Browsers lock their profile with a UNIX-domain socket, and on Linux the sandbox cannot allow a single socket path, only all of them. See [UNIX-domain sockets](#unix-domain-sockets).
- **macOS, with `allowedDomains` set:** localhost is shared with the host (see [Linux vs macOS](#linux-vs-macos)). Every port that a process in the sandbox listens on must therefore be in both `publishedPorts` and `allowedHostPorts`. This includes the driver's port, Firefox's Marionette and WebSocket ports, and the port of the app server under test. Random ports do not work, so pin each one.
- **macOS, with `allowedDomains` unset:** processes in the sandbox can listen on any port, but connections to localhost are refused except to ports in `allowedHostPorts`. Put the same pinned ports in `allowedHostPorts`. `publishedPorts` is not needed.

### Driver configuration

These are the settings your driver needs, by platform and mode. The browser's store path changes when nixpkgs updates, so read it from an environment variable, like the example shells' `CHROME_BIN`, rather than hard-coding it.

Chrome flags:

| Flag | Linux | macOS, `allowedDomains` set | macOS, `allowedDomains` unset |
| --- | --- | --- | --- |
| `--no-sandbox` | no | yes | yes |
| `--remote-debugging-pipe` | no | yes | yes |

Firefox needs no flags beyond `-headless`. On macOS, `pkgs.firefox` has no `bin/`: set its `binary` to `<pkgs.firefox>/Applications/Firefox.app/Contents/MacOS/firefox`, where `<pkgs.firefox>` is the package's store path.

Driver and session settings:

| Setting | Linux | macOS, `allowedDomains` set | macOS, `allowedDomains` unset |
| --- | --- | --- | --- |
| Fixed driver ports: `chromedriver --port`, or `geckodriver --port`, `--marionette-port` and `--websocket-port` | no | yes | yes |
| The `proxy` capability: `manual`, with `httpProxy` and `sslProxy` set to `$HTTPS_PROXY` without the `http://` | no | yes | no |
| The `acceptInsecureCerts: true` capability | no | yes | no |

Chrome's `--no-sandbox` can also be built into the package, with `pkgs.google-chrome.override { commandLineArgs = "--no-sandbox"; }`. Every launch of that build then runs without Chrome's own sandbox, so use the build only for tests. `--remote-debugging-pipe` cannot go there: chromedriver has to see it in the session's arguments to use the pipe.

A complete example is at [`shells/claude-chromium.shell.nix`](shells/claude-chromium.shell.nix).

> **Security note:** on macOS, the browsers' own sandboxes are switched off: Chrome by `--no-sandbox`, Firefox by the `MOZ_DISABLE_*_SANDBOX` variables that the sandbox sets. Page content therefore runs with the agent's permissions. This sandbox still confines it. Set `acceptInsecureCerts` only when `allowedDomains` is set. Without the proxy, it turns off certificate checking.

## Troubleshooting

If you have a problem, or you think the agent cannot access a file or folder that the defaults should permit, please raise an issue. The most useful attachment is the session directory described below.

### Session directories

Every launch writes a directory that records what it did. The location is `$XDG_STATE_HOME/agent-sandbox`, or `~/.local/state/agent-sandbox` if `$XDG_STATE_HOME` is unset. The name of each directory is `<timestamp>-<pid>-<outName>`, so the newest is last:

```bash
ls -t ~/.local/state/agent-sandbox | head
```

Read `launch.log` first. It records:

- the version of agent-sandbox.nix that built the wrapper
- the configuration the wrapper received
- the expansion of your declared paths on this machine
- all warnings
- the exit status of the sandbox

The other files hold the configuration that the launch was assembled from, so they also show what was allowed:

| File | Platform | What it holds |
|---|---|---|
| `launch.log` | both | What was requested, what was decided, how it ended |
| `proxy.log` | both | The filtering proxy's output: the hosts it allowed, and everything it blocked |
| `seatbelt.sb` | macOS | The seatbelt profile that `sandbox-exec` enforced |
| `bwrap.args` | Linux | The bubblewrap arguments, including every bind |
| `network.json` | Linux | The firewall rules and the routing applied to the sandbox |

The sandbox keeps the directories of the newest 25 launches, and prunes the others at the next launch. It never prunes the directory of a session whose sandbox still runs, whatever its age.

To watch the proxy reject domains as they happen:

```bash
tail -f "$(ls -dt ~/.local/state/agent-sandbox/* | head -1)/proxy.log"
```

A session directory holds no secrets, so it is safe to attach to an issue.

### Probe the sandbox interactively

`launch.log` records what the sandbox was configured to allow. To see what a process actually hits, wrap `bash` itself with the same config as your agent, and explore. [`debug/bash.shell.nix`](debug/bash.shell.nix) is a template you can use directly. Copy your agent's `rwDirs`, `rwFiles`, `allowedPackages`, and `allowedDomains` into it, then run `nix-shell debug/bash.shell.nix`.

The shell has exactly the same filesystem view and the same restrictions as your agent. Try these:

```bash
ls $HOME/.claude                  # should work if in rwDirs (symlinked)
cat ~/.ssh/id_ed25519             # should fail: undeclared files in $HOME are not readable
which git                         # allowedPackages should be on PATH
curl https://example.com          # should fail if not in allowedDomains
```

If a path the agent needs is blocked, add it to `rwDirs` or `rwFiles`, or to `roDirs` or `roFiles` for read-only access.

### Deriving a network allowlist

The proxy logs all of the domains it allows or blocks, so you can build an allowlist from a real session rather than by guesswork. Watch the log while you use the agent:

```bash
tail -f "$(ls -dt ~/.local/state/agent-sandbox/* | head -1)/proxy.log"
```

The quickest way to see the whole picture is to allow all domains:

```nix
allowedDomains = { "*" = "*"; };
```

The agent works normally, and the log names each host on first contact. Replace the `"*"` entry with what you saw, then run again and confirm nothing is blocked.

Keep the methods as narrow as the agent allows. Use `[ "GET" "HEAD" ]` for anything it only reads from. Use [path rules](#path-rules) to allow writes to only the paths it needs. An agent that uses WebSockets (Codex does) needs `"*"` for that domain.

### macOS: system denial log

`launch.log` and `seatbelt.sb` show the profile that `sandbox-exec` enforced, not which rule a process tripped. For that, query the system log after a failure:

```bash
log show --predicate 'eventMessage CONTAINS "deny"' --last 1m
```

Nothing in the session directory records this, so pair the log with `seatbelt.sb` when something your config should allow is blocked.

### macOS: gh and other Go tools

On macOS, when you set `allowedDomains`, `gh` (the GitHub CLI) fails HTTPS requests with a certificate error. The filtering proxy uses its own certificate. `git` accepts this certificate, but `gh` and other Go tools reject it on macOS. There is an issue [here](https://github.com/cli/cli/issues/1735) for this on the `gh` repo. Linux is unaffected. The workaround is to use curl instead - most agents will figure this out themselves.

## Security

This section describes what the sandbox protects against, and what it does not protect against, so that you can decide whether it fits your situation. It assumes that you launch the agent from a project directory. A launch from `$HOME` turns off home masking entirely, and the sandbox asks for your permission first.

### What it protects against

The agent can do something it should not do. It can run a bad prompt, process a malicious file, use a compromised dependency, or invent a destructive command. In each case, the sandbox keeps the damage inside the project directory. In detail:

- The agent cannot read your home directory outside the paths you expose. This covers SSH keys, browser sessions, password managers and other projects.
- The agent cannot change or delete files outside the project directory, `rwDirs` and `rwFiles`.
- With `allowedDomains` set, the agent can reach only the domains you allow.
- The agent cannot reach local services such as databases, dev servers or the SSH agent, except on ports in `allowedHostPorts`.
- The agent cannot plant code that runs at your next git command, through `hooks/`, a `core.hooksPath` or `alias.*` entry, or a pointer to a git directory it controls.
- The agent cannot make your repository read objects from elsewhere, because `objects/info/alternates` is read-only.
- The agent can run only `allowedPackages`, and read only their closure in the Nix store, unless you set `allowNix = true`. See [Using Nix inside the sandbox](#using-nix-inside-the-sandbox).
- The agent cannot see or interfere with your other processes, their environment variables, or your terminals.
- The agent cannot widen its sandbox by planting a symlink in a declared path. See [Arguments](#arguments).

### What it doesn't protect against

The sandbox is an isolation boundary. It is not an anonymity boundary, and it is not a defense against an attacker who has already taken over your machine in some other way.

- The agent can fingerprint your machine: hostname, hardware, CPU, RAM, OS version and rough network details. Use a VM or a separate device if that matters.
- The agent can see your username and home directory path. It needs them to resolve paths such as `$HOME/.claude`.
- With `allowNix = true`, the agent can read and execute all of `/nix/store`. The store is world-readable on the host anyway. See [Using Nix inside the sandbox](#using-nix-inside-the-sandbox).
- A launch from a subdirectory still exposes the whole working tree. See [What the sandbox exposes](#what-the-sandbox-exposes).
- The agent can read the whole git directory, including every branch, stash and reflog entry. See [Disabling git](#disabling-git).
- The agent can use every credential you expose through `rwDirs`, `rwFiles` or `env`, such as `~/.claude`, as your shell can.
- The agent can edit its own sandbox definition to weaken the next session's sandbox. The launcher warns when any of `shell.nix`, `flake.nix`, `flake.lock` or `default.nix` at the workspace root is writable. Add each to `roFiles` or `maskedFiles` to prevent this.
- Only the project directory's repo is protected from hook injection. Nested repos, hooks included, are writable.
- The sandbox does not stop an attacker who already has root, or a kernel bug.

### Linux vs macOS

Both platforms enforce the same default protections. The one practical difference is localhost. On Linux, bubblewrap gives the sandbox its own network namespace, so services started inside the sandbox can reach each other on any localhost port. On macOS, `sandbox-exec` shares localhost with the host. Localhost communication inside the sandbox therefore needs the port in `allowedHostPorts`, or all host-local ports allowed with `allowedHostPorts = null;`. The same access also opens those host-local ports.

### Is this the right tool for me?

If your threat model is *"I want my AI agent to not accidentally destroy my work, leak my private files, or talk to random places on the internet,"* this sandbox is a good fit.

If your threat model is *"I assume the agent is actively malicious and need it to be unable to identify my specific machine or my real user account,"* you want a VM with a throwaway user account, or a separate machine.

## Limitations

- `sandbox-exec` is deprecated on macOS. It remains the only native unprivileged sandboxing mechanism. It currently works on macOS 26 (Tahoe) and older, but a future release may break it.
- The sandbox is tested on x86_64-linux, aarch64-linux and aarch64-darwin. x86_64-darwin should work but is untested.

## Similar projects

There are several other tools for sandboxing AI agents. Here are a few:

[Anthropic sandbox-runtime (srt)](https://github.com/anthropic-experimental/sandbox-runtime/tree/main): an npm package that also uses bubblewrap on Linux and sandbox-exec on macOS.

[jail.nix](https://git.sr.ht/~alexdavid/jail.nix): a nix library that builds bubblewrap sandboxes. It is not agent-specific, but you can use it to sandbox agents. Linux only.

[jailed-agents](https://github.com/andersonjoseph/jailed-agents): a nix library that provides pre-configured per-agent sandboxes with bubblewrap. Linux only.

[agent-box](https://github.com/fletchgqc/agentbox): a Rust CLI that uses disposable containers with Jujutsu or Git worktrees. macOS and Linux.

[ai-jail](https://github.com/akitaonrails/ai-jail): a Rust CLI that sandboxes agents with bubblewrap (with Landlock and seccomp) on Linux and sandbox-exec on macOS. It is configured with a TOML file in the project directory.
