# Example shells

Worked `shell.nix` examples for [agent-sandbox.nix](../README.md). Run one with
`nix-shell shells/<file>`, or copy it into your project and adjust it.

| Shell | Demonstrates |
| --- | --- |
| [`claude.shell.nix`](claude.shell.nix) | The `claude` template written as a plain `shell.nix`, for projects that do not use flakes |
| [`claude-chromium.shell.nix`](claude-chromium.shell.nix) | `allowHeadlessBrowsers`: browser tests against a headless Chromium-engine browser inside the sandbox |
| [`claude-docker-playwright.shell.nix`](claude-docker-playwright.shell.nix) | `publishedPorts`: a docker container on the host drives a dev server the agent runs |
| [`claude-docker-postgres.shell.nix`](claude-docker-postgres.shell.nix) | `allowedHostPorts`: the agent reaches a Postgres container on the host through a loopback-published port |
| [`claude-nix.shell.nix`](claude-nix.shell.nix) | `allowNix` and `allowUnixSockets`: letting the agent run nix inside the sandbox |
| [`claude-uv.shell.nix`](claude-uv.shell.nix) | uv and Python: the cache directories and library paths uv needs |
| [`opencode-ollama.shell.nix`](opencode-ollama.shell.nix) | `allowedHostPorts` with no internet access: the agent reaches only Ollama on the host |

Each file imports the published library from GitHub, so it works when copied
out of this repository.
