# Changelog

## [6.4.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.3.0...v6.4.0) (2026-12-27)


### Features

* masked path glob pattern support ([#277](https://github.com/archie-judd/agent-sandbox.nix/issues/277)) ([7dfa063](https://github.com/archie-judd/agent-sandbox.nix/commit/7dfa063c72ec9f29e440127d2be50c2ded41fedd))

## [6.3.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.2.1...v6.3.0) (2026-12-22)


### Features

* symlinkScanExcludes ([#274](https://github.com/archie-judd/agent-sandbox.nix/issues/274)) ([d916b4b](https://github.com/archie-judd/agent-sandbox.nix/commit/d916b4b3a34a5571554b7a161573d50c31e31de1))

## [6.2.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.2.0...v6.2.1) (2026-12-21)


### Bug Fixes

* **darwin:** deny outbound IPv6 in open mode ([#270](https://github.com/archie-judd/agent-sandbox.nix/issues/270)) ([aa0736b](https://github.com/archie-judd/agent-sandbox.nix/commit/aa0736b36f295b8deb65bb43bad9768337be2a12))

## [6.2.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.7...v6.2.0) (2026-12-21)


### Features

* allow specific port filtering on allowedDomains ([#268](https://github.com/archie-judd/agent-sandbox.nix/issues/268)) ([649cb54](https://github.com/archie-judd/agent-sandbox.nix/commit/649cb541fd32a927aea22ab4af5712ba0859a00b))

## [6.1.7](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.6...v6.1.7) (2026-12-18)


### Bug Fixes

* **git:** make sibling worktree gitdirs readonly ([#266](https://github.com/archie-judd/agent-sandbox.nix/issues/266)) ([424e80c](https://github.com/archie-judd/agent-sandbox.nix/commit/424e80c90d2d8e49c2ad13040a11653cc4bba3ee))

## [6.1.6](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.5...v6.1.6) (2026-12-17)


### Bug Fixes

* warn when wrapper config files are writable ([#264](https://github.com/archie-judd/agent-sandbox.nix/issues/264)) ([39c5054](https://github.com/archie-judd/agent-sandbox.nix/commit/39c50549fcb318055a992030073e2b5afebc2cbf))

## [6.1.5](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.4...v6.1.5) (2026-12-14)


### Bug Fixes

* log scanned dirs and print summary first ([#261](https://github.com/archie-judd/agent-sandbox.nix/issues/261)) ([4950e61](https://github.com/archie-judd/agent-sandbox.nix/commit/4950e6172df69f4f9381a38a0b2f93e3ad9522c0))

## [6.1.4](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.3...v6.1.4) (2026-12-13)


### Bug Fixes

* warn for slow symlink scan ([#259](https://github.com/archie-judd/agent-sandbox.nix/issues/259)) ([7bb1360](https://github.com/archie-judd/agent-sandbox.nix/commit/7bb1360c88ccd42fdb040dd6c1013529c01cd955))

## [6.1.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.2...v6.1.3) (2026-12-12)


### Bug Fixes

* keep declared env private and delete it at exit ([#257](https://github.com/archie-judd/agent-sandbox.nix/issues/257)) ([03e7369](https://github.com/archie-judd/agent-sandbox.nix/commit/03e7369c9742d97b44e924128ad183d588c02ab4))

## [6.1.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.1...v6.1.2) (2026-12-12)


### Bug Fixes

* **launcher:** don't scan a declared `/nix/store` ([#255](https://github.com/archie-judd/agent-sandbox.nix/issues/255)) ([9e6c787](https://github.com/archie-judd/agent-sandbox.nix/commit/9e6c787a4e2e6ba19ea563be8dec0b0dbcc2e1b7))

## [6.1.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.1.0...v6.1.1) (2026-12-11)


### Bug Fixes

* ensure declared env values are absent from /proc/1/cmdline ([#253](https://github.com/archie-judd/agent-sandbox.nix/issues/253)) ([17e6fca](https://github.com/archie-judd/agent-sandbox.nix/commit/17e6fca752bc21f8d0b518d11c5fd1c5e14f477c))

## [6.1.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.5...v6.1.0) (2026-12-06)


### Features

* allow multiple schemes for injected credentials ([#249](https://github.com/archie-judd/agent-sandbox.nix/issues/249)) ([292cd3e](https://github.com/archie-judd/agent-sandbox.nix/commit/292cd3e301f501aeca61b53a4f4cfd86aa5b5a7d))

## [6.0.5](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.4...v6.0.5) (2026-12-05)


### Bug Fixes

* warn and skip missing masked paths ([#247](https://github.com/archie-judd/agent-sandbox.nix/issues/247)) ([52c3334](https://github.com/archie-judd/agent-sandbox.nix/commit/52c333406c6adddb8075a11ff9eec194692cd8a8))

## [6.0.4](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.3...v6.0.4) (2026-12-05)


### Bug Fixes

* **opencode:** allow git stat on macos ([#245](https://github.com/archie-judd/agent-sandbox.nix/issues/245)) ([872a372](https://github.com/archie-judd/agent-sandbox.nix/commit/872a3723e873cc5163aaa19e8d12b5909425d353))

## [6.0.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.2...v6.0.3) (2026-11-30)


### Bug Fixes

* don't warn about git if no git ([#241](https://github.com/archie-judd/agent-sandbox.nix/issues/241)) ([cbb69bb](https://github.com/archie-judd/agent-sandbox.nix/commit/cbb69bb9b4e8b87e668272c38a6f05bbac11098f))

## [6.0.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.1...v6.0.2) (2026-11-30)


### Bug Fixes

* don't warn about symlinks in bound dirs ([#240](https://github.com/archie-judd/agent-sandbox.nix/issues/240)) ([baa129c](https://github.com/archie-judd/agent-sandbox.nix/commit/baa129c1678c4df889df4d5062dedcc44cd8d694))

## [6.0.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v6.0.0...v6.0.1) (2026-11-29)


### Bug Fixes

* **macos:** disallow sending signals to the host ([#238](https://github.com/archie-judd/agent-sandbox.nix/issues/238)) ([fd3221a](https://github.com/archie-judd/agent-sandbox.nix/commit/fd3221a201ce3c732fddb4d2821fa6c49a9bab81))

## [6.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.14.2...v6.0.0) (2026-11-29)


### ⚠ BREAKING CHANGES

* Java and Maven no longer trust the proxy by default. Set javaProxyIntegration = true to restore it.

### Features

* gate Java proxy integration behind a flag ([#236](https://github.com/archie-judd/agent-sandbox.nix/issues/236)) ([9babba4](https://github.com/archie-judd/agent-sandbox.nix/commit/9babba4d845487e7dc705ec85bcd35766aac241e))

## [5.14.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.14.1...v5.14.2) (2026-11-29)


### Bug Fixes

* keep git dir read-only in a read-only workspace ([#234](https://github.com/archie-judd/agent-sandbox.nix/issues/234)) ([cc7e0d1](https://github.com/archie-judd/agent-sandbox.nix/commit/cc7e0d1d8103617ffb6df86c897308e7726bb25b))

## [5.14.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.14.0...v5.14.1) (2026-11-29)


### Bug Fixes

* refuse launch with NoNewPrivs ([#232](https://github.com/archie-judd/agent-sandbox.nix/issues/232)) ([1d676cf](https://github.com/archie-judd/agent-sandbox.nix/commit/1d676cf6bb41660bb9e44e7a6d8f0d46c12a835f))

## [5.14.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.13.2...v5.14.0) (2026-11-29)


### Features

* java proxy integration ([#230](https://github.com/archie-judd/agent-sandbox.nix/issues/230)) ([96928b6](https://github.com/archie-judd/agent-sandbox.nix/commit/96928b62f3072c0ccbe754c2a3ee2bc140ea8348))

## [5.13.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.13.1...v5.13.2) (2026-11-28)


### Bug Fixes

* allow disabling git with a mask ([#228](https://github.com/archie-judd/agent-sandbox.nix/issues/228)) ([1f2adf3](https://github.com/archie-judd/agent-sandbox.nix/commit/1f2adf368f0846ec9a21138f7f94cb65abcd8b2c))

## [5.13.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.13.0...v5.13.1) (2026-11-28)


### Bug Fixes

* speedup symlink traversals ([#226](https://github.com/archie-judd/agent-sandbox.nix/issues/226)) ([470bc9e](https://github.com/archie-judd/agent-sandbox.nix/commit/470bc9e4745c5481312528f273d97646c9093929))

## [5.13.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.12.0...v5.13.0) (2026-11-28)


### Features

* masked paths ([#224](https://github.com/archie-judd/agent-sandbox.nix/issues/224)) ([e1dc8b5](https://github.com/archie-judd/agent-sandbox.nix/commit/e1dc8b5d7c267f38e97ab29121bc32023d69d950))

## [5.12.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.11.1...v5.12.0) (2026-11-28)


### Features

* aws-sigv4 scheme for injectedCredentials ([#219](https://github.com/archie-judd/agent-sandbox.nix/issues/219)) ([77cbca2](https://github.com/archie-judd/agent-sandbox.nix/commit/77cbca2080dc428693884d74aba344be509fcfe6))

## [5.11.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.11.0...v5.11.1) (2026-11-28)


### Bug Fixes

* **launcher:** check sub-directories for symlinks as well ([#216](https://github.com/archie-judd/agent-sandbox.nix/issues/216)) ([f9b0cf5](https://github.com/archie-judd/agent-sandbox.nix/commit/f9b0cf50dce7a042e04803b795d5236ee6330c8c))

## [5.11.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.10.0...v5.11.0) (2026-11-28)


### Features

* bind store targets of workspace symlinks ([#218](https://github.com/archie-judd/agent-sandbox.nix/issues/218)) ([d117fee](https://github.com/archie-judd/agent-sandbox.nix/commit/d117fee318e3426665b7a2da031216f163f6bb60))

## [5.10.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.9.0...v5.10.0) (2026-11-11)


### Features

* log injected credentials ([#211](https://github.com/archie-judd/agent-sandbox.nix/issues/211)) ([277aeef](https://github.com/archie-judd/agent-sandbox.nix/commit/277aeefb7b566d02cc6c31b5a735d6e610e556ec))

## [5.9.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.8.0...v5.9.0) (2026-11-10)


### Features

* antigravity-cli template ([#209](https://github.com/archie-judd/agent-sandbox.nix/issues/209)) ([20e534a](https://github.com/archie-judd/agent-sandbox.nix/commit/20e534ab2640b1f8fd96fe8a679339b0bd4e19bc))

## [5.8.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.7.1...v5.8.0) (2026-11-10)


### Features

* injectedCredentials ([#207](https://github.com/archie-judd/agent-sandbox.nix/issues/207)) ([dcab096](https://github.com/archie-judd/agent-sandbox.nix/commit/dcab0968a0946a063981e7f6c98b41a102238352))

## [5.7.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.7.0...v5.7.1) (2026-11-05)


### Bug Fixes

* **darwin:** deny process info instead of starting a new session ([#204](https://github.com/archie-judd/agent-sandbox.nix/issues/204)) ([d78cfcd](https://github.com/archie-judd/agent-sandbox.nix/commit/d78cfcd59a99f382bcad9dcf73b530a4751facd0))

## [5.7.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.5...v5.7.0) (2026-10-28)


### Features

* **proxy:** allow per-path rules for allowedDomains ([#202](https://github.com/archie-judd/agent-sandbox.nix/issues/202)) ([dbc373b](https://github.com/archie-judd/agent-sandbox.nix/commit/dbc373b49edf2df48626e9360f33e4e76290f4c6))

## [5.6.5](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.4...v5.6.5) (2026-10-28)


### Bug Fixes

* **linux:** bind an empty resolv.conf in restricted mode ([#200](https://github.com/archie-judd/agent-sandbox.nix/issues/200)) ([f90f7af](https://github.com/archie-judd/agent-sandbox.nix/commit/f90f7af92792f9d7aeb0fe159c1c15011fc3dbd3))

## [5.6.4](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.3...v5.6.4) (2026-10-26)


### Bug Fixes

* **darwin:** let nix 2.34.9 stat the Rosetta runtime ([42ce94b](https://github.com/archie-judd/agent-sandbox.nix/commit/42ce94b657e85dae6a6d5f30d4ee0ee70399ce9f))

## [5.6.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.2...v5.6.3) (2026-10-18)


### Bug Fixes

* **darwin:** restore resize and Ctrl+Z under the new session ([#194](https://github.com/archie-judd/agent-sandbox.nix/issues/194)) ([407b549](https://github.com/archie-judd/agent-sandbox.nix/commit/407b549e0e1d2440212c5160259a48e26c0af833))

## [5.6.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.1...v5.6.2) (2026-10-17)


### Bug Fixes

* **darwin:** forward terminal resizes to the sandbox ([#192](https://github.com/archie-judd/agent-sandbox.nix/issues/192)) ([1e09e34](https://github.com/archie-judd/agent-sandbox.nix/commit/1e09e348a5b3304801bae0d97290ff972fe3ab1e))

## [5.6.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.6.0...v5.6.1) (2026-10-14)


### Bug Fixes

* **linux:** disable IPv6 on the sandbox's network interface ([#190](https://github.com/archie-judd/agent-sandbox.nix/issues/190)) ([427b320](https://github.com/archie-judd/agent-sandbox.nix/commit/427b3207c8ddb385b360d1d02a4c6e93fcef0d5c))

## [5.6.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.5.3...v5.6.0) (2026-10-13)


### Features

* print version and session at launch ([#188](https://github.com/archie-judd/agent-sandbox.nix/issues/188)) ([3cb1e72](https://github.com/archie-judd/agent-sandbox.nix/commit/3cb1e72cf9873b9f2ab4f759fea41be1eff4d22b))

## [5.5.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.5.2...v5.5.3) (2026-10-12)


### Bug Fixes

* **darwin:** let the sandbox control its new terminal ([8e1e563](https://github.com/archie-judd/agent-sandbox.nix/commit/8e1e563ca1881d2bb6f0c7606a2b205dbba12827))

## [5.5.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.5.1...v5.5.2) (2026-10-12)


### Bug Fixes

* **darwin:** start the sandbox in its own session ([#185](https://github.com/archie-judd/agent-sandbox.nix/issues/185)) ([41477e2](https://github.com/archie-judd/agent-sandbox.nix/commit/41477e251b85aca18d3291af73616026a0208435))

## [5.5.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.5.0...v5.5.1) (2026-10-11)


### Bug Fixes

* **darwin:** block procargs reads of host processes ([#183](https://github.com/archie-judd/agent-sandbox.nix/issues/183)) ([9253163](https://github.com/archie-judd/agent-sandbox.nix/commit/925316356e501ccf3a90f427d4df70c302a0fd92))

## [5.5.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.4.1...v5.5.0) (2026-10-06)


### Features

* allowHeadlessBrowsers ([#179](https://github.com/archie-judd/agent-sandbox.nix/issues/179)) ([bfad3a1](https://github.com/archie-judd/agent-sandbox.nix/commit/bfad3a1818d36c62257e0bac3c4b3852b8b7b5c2))

## [5.4.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.4.0...v5.4.1) (2026-09-29)


### Bug Fixes

* launch in a subshell ([#172](https://github.com/archie-judd/agent-sandbox.nix/issues/172)) ([542427e](https://github.com/archie-judd/agent-sandbox.nix/commit/542427ebb50039e00e08f8f928dc55921cac259a))

## [5.4.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.3.1...v5.4.0) (2026-09-28)


### Features

* workspaceDir ([#169](https://github.com/archie-judd/agent-sandbox.nix/issues/169)) ([ee965e5](https://github.com/archie-judd/agent-sandbox.nix/commit/ee965e584f5a94d374ea4e8ea6ee47187ea4e79e))

## [5.3.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.3.0...v5.3.1) (2026-09-26)


### Bug Fixes

* **darwin:** run git hooks when the gitdir is outside the launch directory ([#167](https://github.com/archie-judd/agent-sandbox.nix/issues/167)) ([a70a90c](https://github.com/archie-judd/agent-sandbox.nix/commit/a70a90cb4e730e4edbc49fc6bd76fbaf76b794eb))

## [5.3.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.10...v5.3.0) (2026-09-18)


### Features

* **allowNix:** refuse a trusted user, confirm an unsandboxed daemon ([#163](https://github.com/archie-judd/agent-sandbox.nix/issues/163)) ([0349ba0](https://github.com/archie-judd/agent-sandbox.nix/commit/0349ba0055899b6a39f92ee26c296a1d08603a9a))

## [5.2.10](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.9...v5.2.10) (2026-09-18)


### Bug Fixes

* **darwin:** follow symlink chains ([#160](https://github.com/archie-judd/agent-sandbox.nix/issues/160)) ([4664d0b](https://github.com/archie-judd/agent-sandbox.nix/commit/4664d0b438c37b99628ae1de837ca18bd82fc0a5))

## [5.2.9](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.8...v5.2.9) (2026-09-13)


### Bug Fixes

* correct AUDIT_ARCH_AARCH64 in the AF_UNIX seccomp filter ([21d13be](https://github.com/archie-judd/agent-sandbox.nix/commit/21d13bec3deeb4c427fa0d6c98f97ef4b4e37638))

## [5.2.8](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.7...v5.2.8) (2026-09-13)


### Bug Fixes

* sync shell version ([7097ca1](https://github.com/archie-judd/agent-sandbox.nix/commit/7097ca13cb2129406373abc56816bae38e3b5573))

## [5.2.7](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.6...v5.2.7) (2026-09-13)


### Bug Fixes

* **git:** pin objects/info/alternates in every gitdir ([#153](https://github.com/archie-judd/agent-sandbox.nix/issues/153)) ([2b6647a](https://github.com/archie-judd/agent-sandbox.nix/commit/2b6647a5e2a04675d30833ed7fe269205aacc50b))
* **proxy:** bound upstream dials and cap concurrent connections ([#147](https://github.com/archie-judd/agent-sandbox.nix/issues/147)) ([baa4ae3](https://github.com/archie-judd/agent-sandbox.nix/commit/baa4ae32a3283edcfb5ac8bc0a406a3561c2505a))
* **proxy:** cap request headers, deadline the client handshake, log accept backoff ([#149](https://github.com/archie-judd/agent-sandbox.nix/issues/149)) ([484524a](https://github.com/archie-judd/agent-sandbox.nix/commit/484524a05dab5b9f120ae1e4df3a2d3a958252bf))
* **proxy:** document + test default policy ([#152](https://github.com/archie-judd/agent-sandbox.nix/issues/152)) ([b4e36b2](https://github.com/archie-judd/agent-sandbox.nix/commit/b4e36b2effafc2611f1ea0556db60cee1fa0e7f4))
* **proxy:** fold hostnames ASCII-only and refuse a non-ASCII host ([#151](https://github.com/archie-judd/agent-sandbox.nix/issues/151)) ([019780f](https://github.com/archie-judd/agent-sandbox.nix/commit/019780facaf266b3b7e08b4095ff4857f76ef4d0))
* **proxy:** require the Host header to match the CONNECT host ([#150](https://github.com/archie-judd/agent-sandbox.nix/issues/150)) ([8813839](https://github.com/archie-judd/agent-sandbox.nix/commit/8813839576a062c169589cf68479e9e835293816))

## [5.2.6](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.5...v5.2.6) (2026-09-12)


### Bug Fixes

* **launcher:** always set SANDBOX_PROXY_REDIRECT ([4a30596](https://github.com/archie-judd/agent-sandbox.nix/commit/4a305962be3b27a7807117e12c9905d947aa7eb5))
* **proxy:** disallow , and = in redirects ([#146](https://github.com/archie-judd/agent-sandbox.nix/issues/146)) ([f1397bc](https://github.com/archie-judd/agent-sandbox.nix/commit/f1397bcd42363b046c7cde1273be887d1e26a62c))

## [5.2.5](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.4...v5.2.5) (2026-09-11)


### Bug Fixes

* **linux:** refuse launch for unresolved symlink hop ([#143](https://github.com/archie-judd/agent-sandbox.nix/issues/143)) ([8b72979](https://github.com/archie-judd/agent-sandbox.nix/commit/8b729792aaf573dd8205d095dc5d7e7fa8252ff4))

## [5.2.4](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.3...v5.2.4) (2026-09-11)


### Bug Fixes

* **darwin:** deny writes to read-only paths inside writable ones ([#140](https://github.com/archie-judd/agent-sandbox.nix/issues/140)) ([461ea4b](https://github.com/archie-judd/agent-sandbox.nix/commit/461ea4b0e7a6559d4f380b07bf9b03c8f725388d))

## [5.2.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.2...v5.2.3) (2026-09-09)


### Bug Fixes

* set PKG_CONFIG_PATH ([#138](https://github.com/archie-judd/agent-sandbox.nix/issues/138)) ([f801173](https://github.com/archie-judd/agent-sandbox.nix/commit/f8011734d69bbe2fdc0c3f568a7bb3ec98535e47))

## [5.2.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.1...v5.2.2) (2026-09-09)


### Bug Fixes

* **allowNix:** ensure daemon ([#135](https://github.com/archie-judd/agent-sandbox.nix/issues/135)) ([8fa9e44](https://github.com/archie-judd/agent-sandbox.nix/commit/8fa9e44e12eefd1bcd63a663c8ed40eec26f6ef1))

## [5.2.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.2.0...v5.2.1) (2026-09-08)


### Bug Fixes

* **darwin:** restrict nix store reads to symlinked files + allowedPackages ([#133](https://github.com/archie-judd/agent-sandbox.nix/issues/133)) ([61bdf31](https://github.com/archie-judd/agent-sandbox.nix/commit/61bdf31ca9426e4f7fb77632e188c172a13fbae9))

## [5.2.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.1.0...v5.2.0) (2026-09-06)


### Features

* **commonTools:** add curl ([e9cd55d](https://github.com/archie-judd/agent-sandbox.nix/commit/e9cd55db3bef751f41de02ea43a16bb3bebbd909))

## [5.1.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v5.0.0...v5.1.0) (2026-09-05)


### Features

* **proxy:** websockets ([#127](https://github.com/archie-judd/agent-sandbox.nix/issues/127)) ([4f1b185](https://github.com/archie-judd/agent-sandbox.nix/commit/4f1b1854f3048c8e0145a8b3c3e847af98214d55))


### Bug Fixes

* **proxy:** write the 101 handshake in a single write ([#129](https://github.com/archie-judd/agent-sandbox.nix/issues/129)) ([e9176ab](https://github.com/archie-judd/agent-sandbox.nix/commit/e9176ab0299d29eb92f6ea5d526088c8bc7f9f90))

## [5.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.2.0...v5.0.0) (2026-09-05)


### ⚠ BREAKING CHANGES

* rename allowedLocalPorts -> allowedHostPorts

### Features

* allowedInboundPorts — host-to-sandbox TCP port forwards ([#116](https://github.com/archie-judd/agent-sandbox.nix/issues/116)) ([c84478a](https://github.com/archie-judd/agent-sandbox.nix/commit/c84478ae3ccd0f6fbbc790ef2ce6907e9e4390db))
* rename allowedLocalPorts -&gt; allowedHostPorts ([99b75c8](https://github.com/archie-judd/agent-sandbox.nix/commit/99b75c820c9a2b6055250f4de6eb78a7641f855b))

## [4.2.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.1.4...v4.2.0) (2026-09-05)


### Features

* **proxy:** log each allowed host on first contact ([#123](https://github.com/archie-judd/agent-sandbox.nix/issues/123)) ([a69b1ee](https://github.com/archie-judd/agent-sandbox.nix/commit/a69b1eed7e15cede8ba52f90e80df2c6e355ff7c))


### Bug Fixes

* **darwin:** add the session tmpdir to the AF_UNIX socket scope ([#121](https://github.com/archie-judd/agent-sandbox.nix/issues/121)) ([b8c1e45](https://github.com/archie-judd/agent-sandbox.nix/commit/b8c1e459dc9b4765f403e4e1437797a335f0bc1f))

## [4.1.4](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.1.3...v4.1.4) (2026-09-02)


### Bug Fixes

* **darwin:** set CLAUDE_CODE_TMPDIR ([#118](https://github.com/archie-judd/agent-sandbox.nix/issues/118)) ([6e517f5](https://github.com/archie-judd/agent-sandbox.nix/commit/6e517f5e2181bcf227675642456560365cccf47d))

## [4.1.3](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.1.2...v4.1.3) (2026-08-28)


### Bug Fixes

* **git:** grant the work tree root rather than the common git dir's parent ([#102](https://github.com/archie-judd/agent-sandbox.nix/issues/102)) ([bd7a87a](https://github.com/archie-judd/agent-sandbox.nix/commit/bd7a87a5189011adb64ab694ae1014c99ad84b03))

## [4.1.2](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.1.1...v4.1.2) (2026-08-28)


### Bug Fixes

* **darwin:** write $HOME and $TMPDIR to session state dir ([#103](https://github.com/archie-judd/agent-sandbox.nix/issues/103)) ([0f7647a](https://github.com/archie-judd/agent-sandbox.nix/commit/0f7647aacf3bf4a9a45b227edcd9192f426590d9))

## [4.1.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.1.0...v4.1.1) (2026-08-28)


### Bug Fixes

* **launch log:** make bwrap.args readable ([ffd47e0](https://github.com/archie-judd/agent-sandbox.nix/commit/ffd47e0db1b4b4443fef8727f02213932f1bdb86))

## [4.1.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v4.0.0...v4.1.0) (2026-08-27)


### Features

* startup log ([#97](https://github.com/archie-judd/agent-sandbox.nix/issues/97)) ([9451d86](https://github.com/archie-judd/agent-sandbox.nix/commit/9451d86e545490c162bc9b2bbea2254a06f4d0c4))
* version ([#99](https://github.com/archie-judd/agent-sandbox.nix/issues/99)) ([b2217b6](https://github.com/archie-judd/agent-sandbox.nix/commit/b2217b6f91e050608cc5a9f1c75eab54f5859103))

## [4.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v3.0.0...v4.0.0) (2026-08-27)


### ⚠ BREAKING CHANGES

* Linux sandboxes that implicitly relied on AF_UNIX sockets must set allowUnixSockets = true.

### darwin

* allow AF_UNIX bind/connect scoped to writable dirs (CWD + rwD… ([#92](https://github.com/archie-judd/agent-sandbox.nix/issues/92)) ([dbca506](https://github.com/archie-judd/agent-sandbox.nix/commit/dbca50647f4e9f5933b3c573ee7b6e4552526129))

## [3.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.5.1...v3.0.0) (2026-08-25)


### ⚠ BREAKING CHANGES

* migrate to python

### Features

* migrate to python ([7695a5f](https://github.com/archie-judd/agent-sandbox.nix/commit/7695a5f6319275aa75a816787424f57fdd83bfae))

## [2.5.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.5.0...v2.5.1) (2026-08-23)


### Bug Fixes

* **darwin:** refuse binds nested inside another declared bind ([#87](https://github.com/archie-judd/agent-sandbox.nix/issues/87)) ([bd51a8b](https://github.com/archie-judd/agent-sandbox.nix/commit/bd51a8b030c796cbbdbab89c76fab79fe7c26e57))

## [2.5.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.4.1...v2.5.0) (2026-08-23)


### Features

* TODO.md ([8543e1e](https://github.com/archie-judd/agent-sandbox.nix/commit/8543e1eb37e446259cecc473f4f4ea9d8d0d4062))


### Bug Fixes

* **proxy:** disallow addresses resolving to loopback ([#86](https://github.com/archie-judd/agent-sandbox.nix/issues/86)) ([8265aa5](https://github.com/archie-judd/agent-sandbox.nix/commit/8265aa50592d5c3aa3559e7115702bcb8ac399a0))

## [2.4.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.4.0...v2.4.1) (2026-08-20)


### Bug Fixes

* protect the whole repo's gitdir from hook injection ([#79](https://github.com/archie-judd/agent-sandbox.nix/issues/79)) ([147d9af](https://github.com/archie-judd/agent-sandbox.nix/commit/147d9af8c8936c9937767f698d2774a5709ddbe7))

## [2.4.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.3.0...v2.4.0) (2026-08-20)


### Features

* allow launching from home ([#77](https://github.com/archie-judd/agent-sandbox.nix/issues/77)) ([d147b38](https://github.com/archie-judd/agent-sandbox.nix/commit/d147b38fe62a74f70036aa9203df3b7e8956375d))

## [2.3.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.2.1...v2.3.0) (2026-08-19)


### Features

* relicense under MIT ([1462f69](https://github.com/archie-judd/agent-sandbox.nix/commit/1462f69154f33efd6b809ed1a598dd405673128c))

## [2.2.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.2.0...v2.2.1) (2026-07-13)


### Bug Fixes

* **Darwin:** fix whitespace string issue for allowedLocalPort seatbelt str ([637511e](https://github.com/archie-judd/agent-sandbox.nix/commit/637511e5fc7613804e6a4643eea9c73494e35c53))

## [2.2.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.1.0...v2.2.0) (2026-07-10)


### Features

* **allowLocalPorts:** Add cross-platform localNetworkAccess targets ([#68](https://github.com/archie-judd/agent-sandbox.nix/issues/68)) ([3a0930a](https://github.com/archie-judd/agent-sandbox.nix/commit/3a0930a2dc9e24d9f93d4c7998f36b1a0a5d272d))

## [2.1.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.0.1...v2.1.0) (2026-06-18)


### Features

* add claude-nix shell.nix ([76dae03](https://github.com/archie-judd/agent-sandbox.nix/commit/76dae037721b1e9fc83f483631fa84af60acc34d))
* **darwin:** allowNix ([6cea43e](https://github.com/archie-judd/agent-sandbox.nix/commit/6cea43e701186fd8d636bf39f871f06a1f5af0bc))
* **linux:** allowNix ([9f0219d](https://github.com/archie-judd/agent-sandbox.nix/commit/9f0219da1156a206573dcf5ddd117bf10c43aee5))
* **README:** allowNix ([bcea1b2](https://github.com/archie-judd/agent-sandbox.nix/commit/bcea1b28f4ed2c4aff2d2672152d6963f0e5604d))


### Bug Fixes

* **darwin:** resolve real nix daemon socket path ([2e9dd51](https://github.com/archie-judd/agent-sandbox.nix/commit/2e9dd5171b70bb0c727b16f21bdf2351fd285f6c))

## [2.0.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v2.0.0...v2.0.1) (2026-06-16)


### Bug Fixes

* **linux:** bind roFile/rwFile symlinks at their declared paths ([4c9cac0](https://github.com/archie-judd/agent-sandbox.nix/commit/4c9cac00437dbfcdf26cf013e434da53a7954fa2))
* **linux:** don't follow symlinks when binding files ([67e7018](https://github.com/archie-judd/agent-sandbox.nix/commit/67e70185e91eb98983a2dbeea73d870d57ef5477))

## [2.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v1.0.0...v2.0.0) (2026-06-13)


### ⚠ BREAKING CHANGES

* declared rwDirs/rwFiles must exist before launch
* fail closed on git identity instead of fabricating one

### Features

* declared rwDirs/rwFiles must exist before launch ([1342f80](https://github.com/archie-judd/agent-sandbox.nix/commit/1342f808651dd3fe71b28a033158dd76b1df0117))
* fail closed on git identity instead of fabricating one ([f1122d1](https://github.com/archie-judd/agent-sandbox.nix/commit/f1122d1b920831ee6463420eefd8b8206f46a14e))
* roDirs and roFiles read-only bind primitives ([54066d0](https://github.com/archie-judd/agent-sandbox.nix/commit/54066d013545451f1bda2974497ef000c4ae2608))
* roDirs and roFiles read-only bind primitives ([5f8ce44](https://github.com/archie-judd/agent-sandbox.nix/commit/5f8ce44c26c0cfca299f9ac9c534dfe9d1be4773))


### Bug Fixes

* resolve resolv.conf on ubuntu ([cc2d145](https://github.com/archie-judd/agent-sandbox.nix/commit/cc2d1453b43269dc8c3869e4cee160cb7a1d385c))

## [1.0.0](https://github.com/archie-judd/agent-sandbox.nix/compare/v0.1.1...v1.0.0) (2026-06-12)


### ⚠ BREAKING CHANGES

* Renamed extraEnv → env. Pure rename; semantics unchanged.

### Features

* rename API args and replace restrictNetwork with allowedDomains ([a2ee921](https://github.com/archie-judd/agent-sandbox.nix/commit/a2ee921d1ff2b158d8391fb5f22ca5774d5955f8))

## [0.1.1](https://github.com/archie-judd/agent-sandbox.nix/compare/v0.1.0...v0.1.1) (2026-06-10)


### Bug Fixes

* disable .git discovery when $HOME==$REPO_ROOT ([72ac65c](https://github.com/archie-judd/agent-sandbox.nix/commit/72ac65c108761af326e8403c40a736ae755a6b92))
