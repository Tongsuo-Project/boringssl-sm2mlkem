# Chromium Stable BoringSSL native SM2 port validation

## Exact source

- Chromium 159.0.8154.112 BoringSSL pin: `7968531b8f882e3ab4c38fac8d8674231f40442e`.
- Original generic SM2/TLS phase-2 tree: `5d0780aedee1da7312f6554122f21b3921c01fd8`.
- Native port tree: `ce1312f655ca8725004179df1a436c8692bbf112`.
- Native port patch commit (same final tree): `52c0dfc8599c9a9d68f077f99f65f37d1b903e19`.
- Actual build checkout: `50a06351cd3906c19d00b562cacc03c609ec6806`; the patch combines the native changes into one auditable commit on the phase-2 tree. All kernels, table, and arithmetic/point machinery are from the earlier main candidate. Stable does not have main's `DECLARE_ASM_FUNCTION` wrapper, so the two SM2-local headers declare the same C-linkage entrypoints directly. Stable's build.json needs a context adaptation because its upstream assembly lists differ from main. No modification of its existing P-256 cryptographic algorithms.
- `pregenerate-check.log`: all 164 perlasm, 4 internal prefix symbol headers, and five source list tasks match. Public symbol list generation skipped deliberately because host Clang absent.
- `parity-main.log`: native SM2 field/point algorithm source, table, and perlasm and generated architecture files compare byte-identical to the primary candidate. Actual Linux x86-64 native assembly .text, .rodata and .eh_frame match that earlier reviewed object byte-for-byte, including all 268 normalized .text and 14 normalized .eh_frame relocations. This is not an independent proof of binary constant-time behavior on every baseline/compiler.

## Performance

GCC 14.2.0 Release `-O3 -DNDEBUG` on a shared virtual Intel Xeon Platinum 8573C x86-64 host; five pre-specified pinned CPU8 trials, alternating curve order, 500 recorded samples for each operation and curve per trial. The raw harness checked both ends' shared secret in every sampled exchange. Primary values are medians of the five raw trial medians, not a best trial. See `benchmark-method.txt`, `benchmark-env.txt`, `ecdh-raw.csv`, `ecdh-benchmark-summary.txt`. All 20,000 recorded timings are retained in one CSV with mode and trial fields. The preliminary measurements are retained separately, not silently replaced.

| CPU path | Operation | P-256 (us) | SM2 (us) | SM2 overhead |
|---|---|---:|---:|---:|
| ADX/BMI2/AVX2 default | Key generation | 8.197 | 9.4215 | +14.9384% |
| ADX/BMI2/AVX2 default | ECDHE derive | 48.5955 | 54.3485 | +11.8385% |
| Masked ADX/BMI2/AVX2 | Key generation | 8.486 | 10.335 | +21.7888% |
| Masked ADX/BMI2/AVX2 | ECDHE derive | 43.7445 | 57.0245 | +30.3581% |

The default path narrowly meets the 15% target in this environment; the masked fallback does not. Do not extrapolate this to native ARM64 or end-to-end Chromium handshake latency.

Mixed KeyShare test: 1,000 samples per group, all secrets and widths checked. Per-operation medians in us: X25519MLKEM768 47.688/83.706/60.215 and curveSM2MLKEM768 39.157/97.557/80.540 (Generate/Encap/Decap). SM2 group client/server/secret widths 1249/1153/64. Raw data `keyshare-x86.csv`.

## Correctness / security spot checks

- Native Release libraries rebuilt, including actual SM2 assembly; exact final archive hashes in `binaries-x86.sha256`. The build log preserves both the initial missing-'DECLARE_ASM_FUNCTION' compatibility error and the successful corrected rebuild.
- Default and CPU-feature-masked independent OpenSSL-compatible ECDHE adapters each pass 10,005 deterministic cases, including 38 leading-zero secrets. `ecdhe-diff*.log`.
- Independent field and point boundary runner passes 82,344 checks each default and CPU-feature-masked; exact matching output SHA-256 to main. Signed-window targeted cases checked independently. See `native-review*.log` and `signed-window*.log`.
- SysV AMD64 direct raw assembly ABI probe: eight entrypoints preserve required GPRs and canaries, exercise aliased inputs and zero/nonzero coordinate data. `abi-review.log`.
- EC GoogleTest translation unit rebuilt and linked with the final archive: 84 passed and 1 pre-existing disabled test.
- Compact and no-ASM BCM syntax checks completed. These are not runtime coverage.
- Ten authenticated full TLS 1.3 loopback group-4590 exchanges, with RSA and ECDSA certificates: BSSL↔BSSL, BSSL↔OpenSSL 4.0.4 and BSSL↔Tongsuo 8.5.0. Peer hostname/certificate checked and HTTP response succeeds. `interop-summary.log` and `interop-outcomes.log` preserve commands, pass markers and group/version/session-resumption evidence. Private keys, temporary TLS session-data captures and absolute workspace/temp paths are deliberately omitted from the public evidence.

Full native ARM64 timings, native macOS/Windows ABI tests, broad official Clang sanitizer/fuzzer runs, comprehensive independent side-channel review and Chromium browser policy/build gates remain separate. No FIPS claim.

## Reproduce x86 checks

Let `SRC` be the patched exact Stable BoringSSL checkout, `B` its Release build directory, `PKG` this project root and `REF` an independently built OpenSSL SM2 reference adapter. Use the same public tests/benchmarks elsewhere in this project. The additional `ecdh_compare_raw.cc` in this directory is test-only; it adds raw sample logging and an alternate-order argument to the normal ECDHE microbenchmark. It contains no new crypto.

```sh
cmake -S "$SRC" -B "$B" -GNinja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build "$B" --parallel 2 --target crypto ssl
(cd "$SRC"; python3 crypto/fipsmodule/ec/generate_sm2_base_table.py --check; go run ./util/pregenerate -clang= -num-workers=2 -check)

c++ -std=gnu++17 -O3 -DNDEBUG -DSM2_BORINGSSL -I"$SRC/include" -I"$SRC" "$PKG/tests/sm2_ecdh.cc" "$B/libcrypto.a" -pthread -ldl -o sm2-diff
python3 "$PKG/tests/run.py" ./sm2-diff "$REF"
OPENSSL_ia32cap=:~0x80120 python3 "$PKG/tests/run.py" ./sm2-diff "$REF"

c++ -std=gnu++17 -O2 -DNDEBUG -I"$SRC/include" -I"$SRC" "$PKG/tests/independent/native_review_runner.cc" "$B/libcrypto.a" -pthread -ldl -o native-review
python3 "$PKG/tests/independent/native_review.py" ./native-review --random-field 1000 --random-point 10
OPENSSL_ia32cap=:~0x80120 python3 "$PKG/tests/independent/native_review.py" ./native-review --random-field 1000 --random-point 10
python3 "$PKG/tests/independent/signed_window_review.py" ./native-review
OPENSSL_ia32cap=:~0x80120 python3 "$PKG/tests/independent/signed_window_review.py" ./native-review

c++ -std=gnu++17 -O3 -DNDEBUG -DBSSL -Wno-deprecated-declarations -I"$SRC/include" -I"$SRC" ecdh_compare_raw.cc "$B/libcrypto.a" -pthread -ldl -o ecdh-bench-raw
for i in 0 1 2 3 4; do taskset -c 8 ./ecdh-bench-raw "$((i % 2))" > "ecdh-x86-trial-$i.csv"; done
for i in 0 1 2 3 4; do OPENSSL_ia32cap=:~0x80120 taskset -c 8 ./ecdh-bench-raw "$((i % 2))" > "ecdh-x86-nohw-trial-$i.csv"; done

c++ -std=gnu++17 -O3 -DNDEBUG -I"$SRC/include" -I"$SRC" "$PKG/benchmarks/keyshare_bench.cc" "$B/libssl.a" "$B/libcrypto.a" -pthread -ldl -o keyshare-bench
taskset -c 8 ./keyshare-bench 1000 > keyshare-x86.csv

c++ -std=gnu++17 -O3 -DNDEBUG -I"$SRC/include" -I"$SRC" "$PKG/tests/interop/boringssl_peer.cc" "$B/libssl.a" "$B/libcrypto.a" -pthread -ldl -o interop-peer
python3 "$PKG/tests/interop/run.py" ./interop-peer --peer "$OPENSSL404" --peer "$TONGSUO850" --logs private-interop-logs
```

CPU mask **only disables** supported bits; it never enables host-unsupported instructions. Adjust CPU affinity to a valid target core. Treat external peer output as test-sensitive; sanitize before sharing.

### Additional final runtime regressions

- `ec-gtests.log`: 84 EC tests passed; one upstream-disabled test. EC test translation unit rebuilt from final source and linked to final libcrypto.
- `ssl-gtests.log`: 486 SSL tests from 13 suites passed, including group config and KeyShare tests. For fast feedback on a shared machine, the existing unchanged phase-2 SSL test object files (newly recompiled SSL internal object where available) were relinked against final libssl/libcrypto. The native patch modifies no test TLS/shim source. This is runtime coverage of the exact final libraries, not a clean-from-empty complete test build. The full CMake SSL test target also finished compiling and linking before we interrupted its redundant test invocation and dependent shim rebuild to reduce contention; see build-tests.log. We then ran this newly rebuilt SSL executable directly: 486/486 passed again (ssl-gtests-fresh.log and stderr companion). The unrelated interrupted shim archive relink briefly left a truncated archive; a single archive relink restored the exact original 72eec23f... libcrypto SHA-256. No source/tree changed; see restore-archive.log. The relinked and freshly rebuilt SSL binaries both passed.
- `runner-sm2-relink.log`: 19 SM2MLKEM768 tests, including HRR, invalid/truncated share and protocol exclusion checks, passed. `runner-curves-relink.log`: 179 direct CurveTest regressions passed; upstream handoff/hints generated variants explicitly excluded. Old unchanged shim objects relinked to final libssl/libcrypto. Full Go runner and comprehensive upstream security sanitizer coverage are not claimed.

Actual commands for the additional runtime regression:

```sh
cmake --build "$B" --parallel 2 --target ssl_test CMakeFiles/crypto_test.dir/crypto/fipsmodule/ec/ec_test.cc.o
c++ "$B/CMakeFiles/crypto_test.dir/crypto/fipsmodule/ec/ec_test.cc.o" "$B/CMakeFiles/ssl_test.dir/crypto/test/gtest_main.cc.o" "$B/libtest_support_lib.a" "$B/libboringssl_gtest.a" "$B/libcrypto.a" -pthread -o ec-gtests
(cd "$SRC"; /path/to/ec-gtests)
# Relink unchanged existing test objects with exact final libraries for runtime regression.
(cd "$B"; c++ -O3 -DNDEBUG CMakeFiles/ssl_test.dir/crypto/test/gtest_main.cc.o CMakeFiles/ssl_test.dir/ssl/span_test.cc.o CMakeFiles/ssl_test.dir/ssl/ssl_c_test.c.o CMakeFiles/ssl_test.dir/ssl/ssl_internal_test.cc.o CMakeFiles/ssl_test.dir/ssl/ssl_test.cc.o -o /path/to/ssl-test-relink libtest_support_lib.a libboringssl_gtest.a libssl.a libcrypto.a -pthread)
(cd "$SRC"; /path/to/ssl-test-relink)
(cd "$B"; c++ -O3 -DNDEBUG ssl/test/CMakeFiles/bssl_shim.dir/{async_bio,bssl_shim,handshake_util,mock_quic_transport,packeted_bio,settings_writer,test_config,test_state}.cc.o -o /path/to/bssl_shim-relink libssl.a libcrypto.a)
(cd "$SRC/ssl/test/runner"; GOMAXPROCS=2 go test -p 1 -count=1 -args -shim-path /path/to/bssl_shim-relink -test 'SM2MLKEM768*' -num-workers 2 -pipe)
(cd "$SRC/ssl/test/runner"; GOMAXPROCS=2 go test -p 1 -count=1 -args -shim-path /path/to/bssl_shim-relink -test 'CurveTest-*' -skip '*-Split;*-Hints' -num-workers 2 -pipe)
```
