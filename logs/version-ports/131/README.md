# Chromium 131 BoringSSL native SM2 port

**Base:** Chromium 131 pinned BoringSSL cd95210465496ac2337b313cf49f607762abe286. Existing generic Phase 2 tree 89b10c30254509ee5832ed7514de3b8bf0a3c39e. Native port commit f8b562e4c31192f04cc1873c64277d39fb7a1dcd, final tree a3863ab0a89a072a8dc6edd59d906ae08d1b8882.

The port retains Chromium 131's C11 BCM and EC_METHOD layout, including the generic method identity checked by its existing tests. Native packed point/field code is adapted to C syntax and SM2-specific public group dispatch. The original native assembly generators are retained; the exact pinned older BoringSSL pregenerator creates six platform assembly files and its own Bazel/CMake/GN/JSON source lists. The P-256 selectors are reused solely for fixed scans of SM2-specific point tables; P-256 arithmetic and TLS behavior are untouched. The upstream generic/no-asm and small-build paths are retained. No new external runtime dependency.

The exported patch follows the existing two generic Chromium 131 patches. Replay to the generic Phase 2 tree yields the exact tree above. The fixed-base generated table is independently reproducible from RFC 8998 parameters. The native assembly implementation and mathematical scalar recoding are unchanged from the main candidate. Current code preserves all original tests and checks.

An experimental fixed-method-table optimization was rejected before delivery because an existing test checks the generic method pointer identity. A second final-window constant-time scan experiment did not robustly improve the relative performance gap. Both candidates are excluded from the patch series and no test expectation was changed.

## Reproduction

After applying the two generic packs and the native port to a clean pinned checkout:

```
cd boringssl-131
python3 crypto/fipsmodule/ec/generate_sm2_base_table.py --check
go run ./util/pregenerate -num-workers 2 -check
cmake -S . -B build -GNinja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target crypto ssl ssl_test bssl -j3
build/ssl_test
```

Use a test-only build of the repository's `tests/sm2_ecdh.cc` with `-DSM2_BORINGSSL -DSM2_BORINGSSL_LEGACY -Iinclude -I.` and link against `build/libcrypto.a -pthread`; build a second executable from that source against an independent OpenSSL. Run `python3 tests/run.py ./sm2-bssl ./sm2-ref --count 10000`. The host's independent OpenSSL adapter is test-only.

Benchmarks use the included C++ source adapter `initial/ecdh_compare_raw.cc`, built with `g++ -O3 -DNDEBUG -DBSSL -Iinclude -I. ... build/libcrypto.a -pthread`, and alternating curve order via command argument `0` or `1`. The `OPENSSL_ia32cap='~0x0:~0x80120'` fallback mask clears ADX/BMI2/AVX2. See preregistered methods and raw CSVs.

## Reported checks

* Linux x86-64 Release builds of BoringSSL static crypto and ssl libraries, bssl and ssl_test.
* 429/429 SSL and 80/80 focused EC C++ tests pass (existing expectations retained), plus 19/19 focused group-4590 Go runner cases (full, HRR, invalid inputs, TLS1.2 and DTLS/QUIC exclusion), and 221/221 existing direct CurveTest-* regressions (Split/Hints disabled as in earlier baseline checks).
* 10,005 independent ECDHE scalar pairs pass exactly against OpenSSL, including 38 leading-zero secrets. The exact same 10,005 inputs were also re-executed under masked ADX/BMI2/AVX2 and matched the independently produced OpenSSL transcript hash (all output widths and leading-zero count verified).
* 10/10 RSA/ECDSA authenticated TLS 1.3 full connection cases with group 4590: BoringSSL self, Tongsuo and OpenSSL in both roles. Only public-safe command/result summaries are distributed, not transient TLS session data.
* Native assembly emitted for x86-64 and ARM64 Linux, Apple and Windows, Linux native tested. Native ARM64 performance, platform ABI and full browser integration require further production acceptance.
* Initial CPU8 (same host/method as Stable benchmark): P-256 keygen 7.958 µs / SM2 keygen 9.162 µs (+15.1294%); P-256 derive 48.608 µs / SM2 derive 53.8065 µs (+10.6947%). The x86 accelerated 15% generation budget was marginally missed; it is not robustly demonstrated. Feature-masked results are +22.9% and +29.5%. Confirmatory 10-trial P-256/SM2 median keygen 7.9455/9.1585 µs (+15.2665%); derive 48.610/53.800 µs (+10.6768%). All first measurements and confirmatory results retained. CPU7 preliminary and same-CPU main/131 comparison show host scheduling/topology variation. No ARM performance claim.
* Full production constant-time certification, sanitizer/fuzz and browser-wide rollout remain open. No FIPS validation claim.

All evidence is scoped to the exact tree; the provided logs are sanitized to remove local build paths and temporary session material.
