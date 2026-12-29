# Execution evidence index

- `baseline-main-grep.log`, `chromium-deps-evidence.log`, `source-survey-*.log`, `fetch-*.log`: actual source and baseline selection.
- `final-commit-provenance.txt`, `main-phase1-commit.txt`, `main-phase2-commit.txt`, `port-phase1-ec.log`, `port-phase2.log`: commit provenance; intermediate main phase2 and old-port IDs may precede their test-only amendments. `manifest.json` is the final patch/tree authority.
- `main-apply-script.txt`, `apply-script-final-three.txt`, `isolated-index-object-preflight-*.txt`, `patch-replay-*.log`: patch replay and script smoke, including final exact-tree verification. Some earlier runs precede syntax-only/test-only patch amendments.
- `main-ssl-build.log`, `main-ssl-tests-build.log`, `main-ssl-test-full.log`, `main-all-ec-gtests.txt`, `main-targeted-ec-gtests.txt`, `main-full-crypto-test.txt`: main Release builds/test runs. `main-build-initial.txt` shows a build started during parallel edits and is not the final build; `main-ec-build-test.txt` records the deliberately interrupted earlier combined test build.
- `main-go-sm2mlkem*`, `main-go-curve-regression*`, `main-go-x25519-regression*`, `main-go-tls13-regression*`: new and existing main runner cases, JSON results. Initial TLS1.2 test setup error retained; final new test runner configured correct max version.
- `build-chromium-*.log`, `focused-cxx-*.log`, `ec-gtests-chromium-*.log`, `ssl-gtests-chromium-*.log`, `runner-*.log`, `runner-retest-*.log`, `upstream-curve-regression*.log`: release adapters. Full old crypto target builds intentionally interrupted after production libs built; direct EC TU + full SSL tests are separate coverage. Initial old gmock test-only compile problem retained.
- `main-ec-differential.txt`, `differential-chromium-*.log`: independent OpenSSL EC differential test counts, digests and leading-zero cases.
- `build-tongsuo.txt`, `build-openssl404.txt`, `interop-dependencies.txt`, `interop-source.txt`, `main-interop-final.txt`, `chromium-*-interop.txt`, `interop-*` folders: independent full TLS-over-loopback matrix; first main run also retained separately.
- `main-mtls-suites.log`: additional main mTLS and exact cipher suite tests. Per-peer logs in `tests/interoperability/mtls-results/`; ephemeral test credentials were temporary. OpenSSL CLI diagnostics contain test-only session metadata from closed local connections.
- `main-fuzz-smoke.txt`, `fuzz-syntax.txt`: local deterministic smoke and syntax test, not a coverage-guided fuzz campaign.
- `main-gcc-asan-ubsan-build.txt`, `main-gcc-asan-ubsan-run.txt`, `main-gcc-asan-ubsan-address-only-retest.txt`, `gcc-asan-ubsan-tls-smoke/`: complete separate GCC instrumentation builds and actual smoke. Initial LSan runtime fails under ptrace; separate address/UB-only run is not a leak check.
- `tsan-environment-smoke.txt`, `main-gcc-tsan-build.txt`, `main-gcc-tsan-run.txt`, `gcc-tsan-tls-smoke/`: distinct instrumented TSan smoke with concurrent TLS tests.
- `benchmarks/main-x86_64-preliminary/`, `benchmarks/main-tls-x86_64-preliminary/`: raw samples, environment/compiler/commit/archives, explicitly noisy preliminary results. Sanitizer harness timing is not performance evidence.

Read `SUPPORT.md` first for current acceptance status; a log label, build, or test file existing on disk is not in itself a passing result.
