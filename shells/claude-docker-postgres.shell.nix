let
  pkgs = import <nixpkgs> {
    config.allowUnfreePredicate = pkg: pkgs.lib.getName pkg == "claude-code";
  };
  agent-sandbox =
    import
      (fetchTarball "https://github.com/archie-judd/agent-sandbox.nix/archive/refs/tags/v5.14.1.tar.gz") # x-release-please-version
      {
        pkgs = pkgs;
      };
  postgresPort = 5432;
  claude-sandboxed = agent-sandbox.mkSandbox {
    pkg = pkgs.claude-code;
    binName = "claude";
    outName = "claude-sandboxed";
    allowedPackages = agent-sandbox.commonTools ++ [ pkgs.postgresql ];
    rwDirs = [ "$HOME/.claude" ];
    env = {
      CLAUDE_CODE_OAUTH_TOKEN = "$CLAUDE_CODE_OAUTH_TOKEN";
      CLAUDE_CONFIG_DIR = "$HOME/.claude";
      PGHOST = "127.0.0.1";
      PGPORT = toString postgresPort;
    };
    allowedDomains = {
      "anthropic.com" = "*";
      "claude.com" = "*";
    };
    allowedHostPorts = [ postgresPort ];
  };
in
pkgs.mkShell { packages = [ claude-sandboxed ]; }
