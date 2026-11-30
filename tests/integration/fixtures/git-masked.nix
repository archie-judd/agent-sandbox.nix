{ pkgs ? import ../../pinned-nixpkgs.nix { } }:
let
  sandbox = import ../../../default.nix { pkgs = pkgs; };
in sandbox.mkSandbox {
  pkg = pkgs.bashInteractive;
  binName = "bash";
  outName = "sandboxed-bash-git-masked";
  allowedPackages = [ pkgs.coreutils pkgs.git ];
  maskedDirs = [ "$PWD/.git" ];
}
