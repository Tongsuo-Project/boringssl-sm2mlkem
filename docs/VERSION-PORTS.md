# Native SM2-MLKEM768: multi-version integration and validation

## Supported source baselines

The installer selects by actual Git commit (not the advertised Chromium version). A vendor fork with different source needs a reviewed port. The following pins come from the corresponding Chromium DEPS records in [the original baseline evidence](../base-extension/logs/chromium-deps-evidence.log). “Stable” here means the **pinned** Chromium 159.0.8154.112 baseline, not every future stable version.

| Baseline | Original BoringSSL commit | Final patched Git tree |
|---|---|---|
| Chromium 159.0.8154.112 (Stable) | `7968531b8f882e3ab4c38fac8d8674231f40442e` | `ce1312f655ca8725004179df1a436c8692bbf112` |
| Chromium 131.0.6778.85 (historical compatibility) | `cd95210465496ac2337b313cf49f607762abe286` | `a3863ab0a89a072a8dc6edd59d906ae08d1b8882` |
| Fixed upstream BoringSSL main | `f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3` | `0e850e49f59f4d04ab0345b56d859f2bca9d1f81` |

All three retain the original two-phase curve/TLS patches and apply version-specific native optimization changes. The primary arithmetic, table generator and assembly were taken from the validated main native candidate. Stable needs C-linkage and source-list adaptation; 131 additionally needs C-compatible declarations/types and its older EC_METHOD and source-generation infrastructure. No new runtime cryptographic library, ML-KEM implementation, TLS key-share format or signature scheme is introduced. Existing browsers' network-stack integration remains separate: the included 159 TCP socket patch is a source draft, not a complete compiled browser or browser-wide Required policy.

## One-click installer

From a clean checkout with Git identity configured:

```sh
python3 scripts/apply_patch.py /path/to/chromium/src --dry-run
python3 scripts/apply_patch.py /path/to/chromium/src
```

An independent BoringSSL checkout root also works. See [manifest.json](../manifest.json) for the exact patch order and expected tree. Initial installations automatically use the full native series; an already installed, recognized generic phase-2 tree automatically uses the native increment. Any other source variant is rejected; the default never silently falls back to the generic implementation. The legacy explicit `--portable` flag is retained only for existing historical workflows.

The complete series is preflighted with an isolated Git index/object store before installation, then final tree equality is verified. Completed installation is idempotent. Dirty worktrees, worktrees with unrelated Git operations and unrecognized versions are refused. Tests: [installer regression suite](../tests/installer/test_apply_patch.py), [actual main installation](../logs/version-ports/main-apply.log), [main upgrade dry-run](../logs/version-ports/main-incremental-dry-run.log), [actual Stable complete/upgrade](../logs/version-ports/stable-apply.log), [actual 131 complete/upgrade](../logs/version-ports/131-apply.log).

## Microbenchmarks

Times are in microseconds. Both curves are measured in the same library build on the same CPU, not across different hosts. The new port tests use GCC 14.2 Release on the shared virtual Xeon Platinum 8573C host, CPU8 affinity, alternating curve order, 500 recorded operations per curve per trial, median of trial medians. These are component microbenchmarks, not whole TLS or browser latency. The main measurements use the previously recorded method in [the original report](NATIVE-OPTIMIZATION-EN.md).

| Source / CPU path | P-256 Generate | SM2 Generate | Overhead | P-256 Derive | SM2 Derive | Overhead |
|---|---:|---:|---:|---:|---:|---:|
| main, ADX/BMI2 | 8.18 | 9.39 | +14.8% | 48.62 | 54.23 | +11.5% |
| Stable, ADX/BMI2 (5 trials) | 8.197 | 9.4215 | +14.9384% | 48.5955 | 54.3485 | +11.8385% |
| 131, ADX/BMI2 (5 trials) | 7.958 | 9.162 | +15.1294% | 48.608 | 53.8065 | +10.6947% |
| 131, ADX/BMI2 (10 confirmatory trials) | 7.9455 | 9.1585 | +15.2665% | 48.610 | 53.800 | +10.6768% |
| Stable, ADX/BMI2/AVX2 masked | 8.486 | 10.335 | +21.7888% | 43.7445 | 57.0245 | +30.3581% |
| 131, ADX/BMI2/AVX2 masked | 8.2785 | 10.175 | +22.9087% | 43.7055 | 56.585 | +29.4688% |

Stable meets the 15% target on this measured modern x86-64 path, with very little key-generation margin. The tested 131 revision meets the derive target but misses the key-generation target marginally even in the confirmatory run. A final-window 16-entry scan experiment was not selected: it did not improve the performance ratio (+15.3621% key generation in its five prespecified trials). A separate internal-method-pointer experiment was rejected rather than altering the original test assertion. The delivered 131 patch remains the independently validated original revision. Neither older CPU fallback achieves the target here. No physical ARM64 timing was available; cross compilation and QEMU correctness cannot establish that performance target.

Stable hybrid KeyShare timings (1,000 samples per group, medians): X25519MLKEM768 47.688 / 83.706 / 60.215; curveSM2MLKEM768 39.157 / 97.557 / 80.540 (Generate / Encap / Decap). All sampled shared secrets agree, and the group 4590 client/server/secret lengths are 1249/1153/64 bytes.

See the per-version [Stable evidence](../logs/version-ports/stable/README.md) and [Chromium 131 evidence](../logs/version-ports/131/README.md) for raw samples and exact reproduction commands.

## Validation results

| Test | Stable | Chromium 131 |
|---|---|---|
| Linux x86-64 Release crypto/ssl | Built | Built |
| Independent ECDHE reference (default and feature-masked) | 10,005 each pass | 10,005 each pass |
| Independent native field/point boundaries (default and feature-masked) | 82,344 each pass | 82,344 each pass |
| Targeted signed-window boundaries (default and feature-masked) | 1,378 each pass | 1,378 each pass |
| Direct x86-64 SysV ABI | 8 functions pass | 8 functions pass |
| Upstream EC GoogleTests | 84 pass, 1 disabled | 80 pass, 1 disabled |
| Upstream SSL GoogleTests | 486 pass | 429 pass |
| Go direct SM2MLKEM768 protocol suite | 19 pass | 19 pass |
| Go existing CurveTest-* | 179 pass | 221 pass |
| Authenticated TLS 1.3 group 4590 (x86-64) | 10/10 pass | 10/10 pass |
| Linux ARM64 crypto/ssl cross build | Built | Built |
| ARM64 QEMU independent ECDHE | 10,005 pass | 10,005 pass |
| ARM64 QEMU field/point and scalar boundaries | 82,344 + 1,378 pass | 82,344 + 1,378 pass |
| ARM64 QEMU affine conversion | 31,301 pass | 31,301 pass |
| ARM64 direct ABI/raw point-add | 5 functions + 36,828 cases pass | 5 functions + 36,828 cases pass |
| ARM64 QEMU TLS 1.3 group 4590 | 10/10 pass | 10/10 pass |

The native field/point and signed-window suites verify independent mathematical results, not merely agreement between implementations; the ECDHE corpus includes 38 leading-zero secrets in each run. The TLS tests use authenticated RSA and ECDSA certificates and verify actual group 4590, not just handshake completion. On Stable, fresh EC/SSL GoogleTests passed; the Go runner shim uses unchanged test source objects relinked against the final optimized libraries.

See [Stable evidence](../logs/version-ports/stable/README.md), [131 evidence](../logs/version-ports/131/README.md), and [cross-architecture review](PORT-VALIDATION.md) for test commands and exact binaries. The ARM64 integrated checks were executed on the final Linux AArch64 archives linked into QEMU test binaries. The Stable ECDHE run used the byte-exact cached independent OpenSSL transcript from the same deterministic 10,005-case corpus; input and full output digests were verified. All final test logs and archive hashes are in [cross-architecture evidence](../logs/version-ports/cross-architecture/).

## Security and release scope

The native ports share the SM2-specific prime-field arithmetic and fixed-window mathematical invariants already reviewed in [the native security notes](SECURITY-OPTIMIZATION.md). The independent reference is OpenSSL, not the same code path under test. Verify the test source, raw logs, binary hashes and selected architecture-specific evidence before extrapolating results.

Performance and functional correctness do not prove the absence of side channels. Full Chromium build and integration, the browser-wide Required policy and transport selection, Windows/macOS runtime and ABI verification, full final-source sanitizer/fuzz campaigns, compiled-code constant-time review, physical ARM64 benchmarks and independent production/FIPS-boundary approval remain required. Chromium 131 is a historical compatibility target, not a recommendation to deploy an old browser.
