# Local key-share microbenchmark

Build the patched BoringSSL main baseline's static archives using the documented CMake release configuration. Then, from the extension project directory, run:

    python3 benchmarks/run.py --source /path/to/patched/boringssl --build /path/to/cmake/build --output benchmarks/main-x86_64-preliminary --samples 200

This test-only harness compares the existing X25519, P-256, and X25519MLKEM768 TLS key-share classes with the new group 4590 class. A fifth comparator, plain SM2 ECDHE, directly calls the same BoringSSL EC APIs on the internal fixed SM2 group; it does not register a new TLS group or implement field arithmetic.

The harness recreates client and server state for every sample, performs generation, encapsulation (server key generation and shared-secret computation for ECDHE), and decapsulation, and checks agreement and public wire sizes after each sample. It uses a monotonic clock and rotates group execution order between rounds. It records no private keys or shared-secret values.

Measurements from the shared execution environment are preliminary and noisy. The script saves raw CSV samples, median/p95 summaries, compiler/build/CPU details, archive hashes and command logs. The result is not a full handshake or network benchmark, a constant-time test, memory benchmark, or a cycles measurement. Repeat in a dedicated, temperature/frequency-controlled environment with target release builds, both x86-64 and ARM64, before using results for production sizing. End-to-end TLS and weak-network/HRR measurements remain distinct acceptance tasks.

## Full TLS handshake over memory BIOs

    python3 benchmarks/run_tls.py --source /path/to/patched/boringssl --build /path/to/cmake/build --output benchmarks/main-tls-x86_64-preliminary --samples 200 --hrr-samples 20

This run links only BoringSSL. The external OpenSSL CLI generates short-lived test certificates (P-256 ECDSA CA and leaf); the TLS client uses normal trust and hostname verification. The script records actual full TLS handshake message bytes, HRR counts, and completed-handshake timing. It also performs a wrong-hostname negative check and 128 independent group-4590 handshake attempts in four threads sharing otherwise immutable SSL_CTX objects.

The separate forced-HRR scenario uses an intentionally empty initial key_share and does not represent a measured server population or network RTT. Neither the in-process handshake timing nor the threaded smoke result replaces realistic network performance measurement, TSan, or production load testing.
