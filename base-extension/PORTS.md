# Release-version ports

The exact revision selection and pristine source survey are in [BASELINE.md](BASELINE.md). This note covers the two additional required release baselines; main is documented separately. These are isolated local Git commits and patch replay results, not a claim that the changes have landed upstream.

## Patches and commits

| Baseline | Phase 1 EC commit | Phase 2 TLS commit | Per-version internal NIDs (not wire IDs) |
|---|---|---|---|
| Chromium 131.0.6778.85 | `86dd4a9984bb226997d5f9f773ed615030f62b9d` | `8f8272f973752b9f5d0fe9cb292b828a92515e9a` | SM2=966, hybrid=967 |
| Chromium 159.0.8154.112 (Stable) | `3aeb8c4b72c2224e7ee86a1a860d512346b1b431` | `d85e37fb9c854c6fd41ba9ae029790301e3c06c9` | SM2=981, hybrid=982 |
| Chromium 140.0.7339.80 (optional, incomplete) | `cc5e427ef2f3cfcc355ed815361b5d590f88b460` | Not implemented/tested | SM2=966 |

`patches/chromium-131/0001-sm2-ec.patch` and `0002-sm2mlkem-tls.patch`, and the corresponding pair under `patches/chromium-stable/`, are ordered `git format-patch` outputs. **The Chromium 140 directory contains only a Phase 1 EC patch; it is not a supported TLS deployment variant.** No browser uses the numeric NID on the wire: the negotiated TLS group is 4590 in every version. Preserve each tree's generated object numbers and use the respective upstream `crypto/obj/objects.go` generator rather than copying generated NID tables across releases.

Patch replay was verified in isolated temporary Git indexes initialized with each pristine upstream commit. Both patches for each full port pass `git apply --cached --check`, apply in sequence, and produce exactly the committed tree object (131 `89b10c30254509ee5832ed7514de3b8bf0a3c39e`; Stable `5d0780aedee1da7312f6554122f21b3921c01fd8`). The intermediate Phase 1 patch also replays exactly. See `logs/patch-replay-*.log`.

## Adaptation choices

- The stable release's EC and TLS core is sufficiently close to main for the principal Phase 1/2 diffs to apply; its NIDs are still generated in its own tree. Related runner tests use the branch's C++17 API and standard Go ML-KEM.
- Chromium 131 has C EC include files, C-ABI internal declarations, integer EC-group flags, the older `OPENSSL_ARRAY_SIZE` macro, and no `field_is_3_mod_4` field. The SM2 constants and generic Montgomery method remain identical. Its test code uses its local `HexToBIGNUM` helper and its older `bssl::UniquePtr` declarations.
- 131's KeyShare path uses two fixed slots rather than the later variable-list selection. It chooses the first transport-permitted preferred group and optionally one group of the opposite PQ/classical classification, preserving existing order and default selection when 4590 is not configured. QUIC is detected through `ssl->quic_method` on that baseline. A 4590 HRR override on an unsupported transport fails.
- Both versions deny 4590 handshake hints before HRR generation and before resolving the shared secret, and omit 4590 from serialized handoff capabilities. The 131 legacy handback path also explicitly rejects importing/exporting 4590 session or key-share state. This is intentionally unsupported functionality, not a successful handoff interoperability claim.
- The 131 Go runner already contains an independent generic `elliptic.Curve` ECDH helper (test only, not constant time) and its own upstream ML-KEM test implementation. Reuse it with the SM2 curve parameters and compose SM2 first, ML-KEM second. For 131 HRR client tests, first offer X25519MLKEM768 and list SM2 as the second PQ group because the old shim does not support the later `-no-key-shares` flag.
- The newly added test configurations explicitly constrain the 4590-excluded TLS 1.2 client and server test peers to TLS 1.2, rather than expecting a TLS 1.3-capable client not to offer a TLS 1.3 group even if its peer chooses TLS 1.2. Initial unsuccessful test invocation is retained in `logs/runner-chromium-131.log` and the successful correction is in `logs/runner-retest-chromium-131.log`.
- On 131 the test runner normally creates positive legacy split/hints variants automatically; the new 4590 tests explicitly skip those variants because 4590 is disallowed in those modes. No existing upstream test generation or security expectation was changed. The direct upstream curve regression command selects `CurveTest-*` and excludes split/hints via command-line filtering because the handshaker executable was not built (not an assertion that the untested variants pass).
- 131's `Array` is not an STL container for GMock; the new C++ tests compare exact group count/IDs explicitly and compare exact 64-byte secrets using byte comparison. The initial unsupported matcher compiler error is retained in `logs/focused-cxx-build-chromium-131.log`; no production change or relaxed test expectation was made to fix it.

## Executed release-port validation

| Check | Chromium 131 | Chromium Stable |
|---|---|---|
| CMake release `bssl`, `bssl_shim` (includes crypto and ssl libraries) | Pass | Pass |
| Go runner compilation | Pass | Pass |
| Newly added direct Go protocol tests (TCP handshake, HRR, resumption, malformed points/keyshares, TLS 1.2/DTLS/QUIC exclusion) | 19/19 pass | 19/19 pass |
| Selected original direct `CurveTest-*` regressions (split/hints variants not run) | 221/221 pass | 179/179 pass |
| Independent OpenSSL differential ECDHE (1,000 random + 5 boundary vectors per release port) | 1,005/1,005 matched; 4 leading-zero shared secrets | 1,005/1,005 matched; 4 leading-zero shared secrets |
| Full EC translation-unit gtests | 80/80 enabled pass; 1 pre-existing disabled | 83/83 enabled pass; 1 pre-existing disabled |
| Full `ssl_test` binary | 429/429 pass | 486/486 pass |
| Complete `crypto_test` suite | Not run (full target intentionally interrupted in favor of EC and SSL tests) | Not run (full target intentionally interrupted in favor of EC and SSL tests) |

The main independent differential task supplies the broader 10,000-vector coverage; the 1,005-vector runs above are supplementary version compatibility checks and do not substitute for main's requested test count. The original and corrected command outputs remain available in `logs`. In particular:

- `logs/build-chromium-*.log`: compiler, configure, exact release build commands, successful core target linkage, and intentionally interrupted full crypto test compilation.
- `logs/go-compile-chromium-*.log`: Go compile.
- `logs/runner-retest-chromium-131.log` / `logs/runner-chromium-stable.log`: focused protocol results.
- `logs/upstream-curve-regression-retest-chromium-131.log` / `logs/upstream-curve-regression-chromium-stable.log`: selected upstream regressions.
- `logs/differential-chromium-*.log`: reproducible independent compatibility vectors and comparison output, including input/output SHA256 digests.
- `logs/focused-cxx-build-chromium-*.log`, `logs/focused-cxx-rebuild-chromium-131.log`, `logs/ec-gtests-chromium-*-early.log`, `logs/ec-gtests-chromium-stable.log`, `logs/ssl-gtests-chromium-*.log`: focused EC/SSL target commands and results.

This note does not claim that old Chromium browser binaries have been built, that legacy split/hints support has been implemented, that complete upstream test suites passed, or that sanitizer/side-channel tests on all architectures have completed. Refer to the project's independently documented interoperability and security reports for those gates.
