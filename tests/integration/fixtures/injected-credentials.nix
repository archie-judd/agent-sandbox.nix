{ httpbinPort ? "18918", hostEntry ? { scheme = "bearer"; }, secret ? "$SANDBOX_TEST_SECRET", refreshSeconds ? null, pkgs ? import ../../pinned-nixpkgs.nix { } }:
let
  sandbox = import ../../../default.nix { pkgs = pkgs; };
in
sandbox.mkSandbox {
  pkg = pkgs.bash;
  binName = "bash";
  outName = "sandboxed-bash-credentials";
  allowedPackages = [ pkgs.coreutils pkgs.bash pkgs.curl pkgs.gnugrep ];
  allowedDomains = {
    "httpbin.test" = "*";
  };
  _proxyRedirects = {
    "httpbin.test" = "127.0.0.1:${httpbinPort}";
  };
  injectedCredentials = {
    TEST_TOKEN = {
      secret = secret;
      placeholder = "placeholder-value";
      hosts = {
        "httpbin.test" = hostEntry;
      };
    }
    // pkgs.lib.optionalAttrs (refreshSeconds != null) { refreshSeconds = refreshSeconds; };
  };
}
