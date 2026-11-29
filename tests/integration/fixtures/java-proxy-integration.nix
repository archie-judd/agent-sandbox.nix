{ pkgs ? import ../../pinned-nixpkgs.nix { } }:
let
  sandbox = import ../../../default.nix { pkgs = pkgs; };
in
sandbox.mkSandbox {
  pkg = pkgs.bashInteractive;
  binName = "bash";
  outName = "sandboxed-bash";
  allowedPackages = [ pkgs.coreutils ];
  allowedDomains = [ ];
  javaProxyIntegration = true;
  env = {
    MAVEN_ARGS = "-Duser.setting=true";
  };
}
