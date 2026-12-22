# Emits the JSON the launcher reads at startup. Keys are snake_case so the
# Python side needs no per-field name mapping.
{ pkgs, errorPrefix }:
{
  platform,
  outName,
  pkg,
  binName,
  sandboxPath,
  pkgConfigPath,
  allowNix,
  allowUnixSockets,
  allowHeadlessBrowsers,
  javaProxyIntegration,
  rwDirs,
  rwFiles,
  roDirs,
  roFiles,
  maskedDirs,
  maskedFiles,
  env,
  workspaceDir,
  allowedHostPorts,
  publishedPorts,
  closurePathsFile,
  preEntryScript,
  bashWrapper,
  allowedDomains,
  _proxyRedirects ? { },
  injectedCredentials ? { },
}:
let
  sandboxProxy = import ./proxy.nix { pkgs = pkgs; };
  # The proxy's JSON config: { "domain": "*" | ["GET","HEAD"], ... }. A
  # plain list means every domain gets "*".
  mkAllowlistFile =
    allowedDomains:
    let
      attrset =
        if builtins.isList allowedDomains then
          builtins.listToAttrs (
            map (d: {
              name = d;
              value = "*";
            }) allowedDomains
          )
        else
          allowedDomains;
    in
    pkgs.writeText "sandbox-allowlist.json" (builtins.toJSON attrset);

  emptyFile = pkgs.writeText "sandbox-empty" "";

  hostsFile = pkgs.writeText "sandbox-hosts" ''
    127.0.0.1 localhost
    ::1       localhost
  '';

  # The launcher reads the host's nix config with this, before the sandbox
  # exists. Null without allowNix, so a wrapper that never reaches a daemon
  # does not carry nix in its closure.
  nixBinary = if allowNix then "${pkgs.nix}/bin/nix" else null;

  certutilBinary = if builtins.elem "chromium" allowHeadlessBrowsers then "${pkgs.nssTools}/bin/certutil" else null;

  opensslBinary =
    if !javaProxyIntegration then
      null
    else if !(pkgs.lib.versionAtLeast pkgs.openssl.version "3.4") then
      builtins.throw "${errorPrefix} javaProxyIntegration requires OpenSSL 3.4 or newer to build the Java trust store. This nixpkgs has ${pkgs.openssl.version}."
    else
      "${pkgs.openssl.bin}/bin/openssl";

  dependencies =
    if platform == "linux" then
      {
        git = "${pkgs.git}/bin/git";
        bwrap = "${pkgs.bubblewrap}/bin/bwrap";
        pasta = "${pkgs.passt}/bin/pasta";
        nft = "${pkgs.nftables}/bin/nft";
        env = "${pkgs.coreutils}/bin/env";
        python = "${pkgs.python3}/bin/python3";
        nix = nixBinary;
        certutil = certutilBinary;
        openssl = opensslBinary;
      }
    else
      {
        git = "${pkgs.git}/bin/git";
        python = "${pkgs.python3}/bin/python3";
        nix = nixBinary;
        openssl = opensslBinary;
      };

  # Omitted when allowedDomains is unset, so an unrestricted wrapper does
  # not carry the Go proxy in its closure.
  proxy =
    if allowedDomains == null then
      null
    else
      {
        binary = "${sandboxProxy}/bin/sandbox-proxy";
        allowlist_file = "${mkAllowlistFile allowedDomains}";
        redirects = _proxyRedirects;
      };

  platformFields =
    if platform == "linux" then
      {
        hosts_file = "${hostsFile}";
        empty_file = "${emptyFile}";
      }
    else
      { };

  spec = {
    # Read here rather than passed in, like the cacert paths below: it is a
    # constant of this source tree, not something a caller chooses. It is the
    # last release the tree descends from, so a wrapper built from an
    # unreleased or modified checkout reports that release rather than what it
    # actually contains.
    version = pkgs.lib.fileContents ../../version.txt;
    platform = platform;
    out_name = outName;
    sandbox_path = sandboxPath;
    pkg_config_path = pkgConfigPath;
    allow_nix = allowNix;
    allow_unix_sockets = allowUnixSockets;
    allow_headless_browsers = allowHeadlessBrowsers;
    java_proxy_integration = javaProxyIntegration;
    rw_dirs = rwDirs;
    rw_files = rwFiles;
    ro_dirs = roDirs;
    ro_files = roFiles;
    masked_dirs = maskedDirs;
    masked_files = maskedFiles;
    # Keys only. The values are runtime shell expressions, emitted as a
    # fragment launch.sh sources; they never reach Python.
    env_keys = builtins.attrNames env;
    workspace_dir = workspaceDir;
    allowed_host_ports = allowedHostPorts;
    published_ports = map (entry: {
      port = entry.port;
      bind_addr = entry.bindAddr;
    }) publishedPorts;
    closure_paths_file = "${closurePathsFile}";
    cacert_dir = "${pkgs.cacert}/etc/ssl/certs";
    cacert_bundle = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
    cacert_no_trust_rules_bundle = "${pkgs.cacert}/etc/ssl/certs/ca-no-trust-rules-bundle.crt";
    shell = "${bashWrapper}/bin/bash";
    pre_entry_script = "${preEntryScript}";
    sandboxed_binary = "${pkg}/bin/${binName}";
    proxy = proxy;
    injected_credentials = builtins.mapAttrs (name: credential: {
      placeholder = credential.placeholder;
      hosts = builtins.mapAttrs (
        host: entries:
        map (entry: {
          scheme = entry.scheme;
          username = entry.username or null;
          header = entry.header or null;
        }) (pkgs.lib.toList entries)
      ) credential.hosts;
      # The expression goes in quoted as mkEnvFragment quotes it for
      # declare_secret, so the refresher evaluates the expression launch.sh did.
      refresh =
        if credential ? refreshSeconds then
          {
            seconds = credential.refreshSeconds;
            secret = builtins.toJSON credential.secret;
          }
        else
          null;
    }) injectedCredentials;
    dependencies = dependencies;
  }
  // platformFields;
in
pkgs.writeText "${outName}-spec.json" (builtins.toJSON spec)
