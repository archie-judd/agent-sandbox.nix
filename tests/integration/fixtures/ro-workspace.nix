{ pkgs ? import ../../pinned-nixpkgs.nix { } }:
let
  sandbox = import ../../../default.nix { pkgs = pkgs; };
in sandbox.mkSandbox {
  pkg = pkgs.bashInteractive;
  binName = "bash";
  outName = "sandboxed-bash-ro-workspace";
  allowedPackages = [ pkgs.coreutils pkgs.git pkgs.python3Minimal ];
  roDirs = [ "$PWD" ];
}
