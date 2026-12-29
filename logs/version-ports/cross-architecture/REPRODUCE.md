# Reproduce the cross-version independent validation

The test-only script belongs at tests/independent/validate_native_port.sh;
copy native_review_runner_131_portable.cc as
tests/independent/native_review_runner_131.cc. These two files deliberately
reuse the existing independent corpora in tests/independent/ and tests/run.py.

A clean native build (all paths are examples; use the exact manifest source):

    cmake -S "$SRC" -B "$BUILD" -GNinja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
    cmake --build "$BUILD" --target crypto ssl
    g++ -O2 -std=gnu++17 -Wno-deprecated-declarations tests/sm2_ecdh.cc -lcrypto -o "$OUT/sm2-ref"
    CXX=g++ tests/independent/validate_native_port.sh "$SRC" "$BUILD" "$OUT/sm2-ref" "$OUT/default"

Use system OpenSSL headers/library for the independent oracle executable,
never the BoringSSL headers/library being tested. Add --legacy for Chromium
131. The feature-masked x86 path is independently exercised by setting
OPENSSL_ia32cap=:~0x80120 when running the validation script.

The actual ARM64 archives were produced using Zig 0.14.1/Clang 19.1.7 with
these compiler executable wrapper scripts:

    #!/bin/sh
    exec /path/to/zig cc -target aarch64-linux-musl "$@"

    #!/bin/sh
    exec /path/to/zig c++ -target aarch64-linux-musl "$@"

Then:

    cmake -S "$SRC" -B "$BUILD" -GNinja \
      -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64 \
      -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
      -DCMAKE_C_COMPILER=/path/to/zig-arm-cc \
      -DCMAKE_CXX_COMPILER=/path/to/zig-arm-cxx \
      -DCMAKE_ASM_COMPILER=/path/to/zig-arm-cc
    cmake --build "$BUILD" --target crypto ssl -j2
    CXX=/path/to/zig-arm-cxx tests/independent/validate_native_port.sh \
      "$SRC" "$BUILD" "$OUT/sm2-ref" "$OUT/arm" --qemu /path/to/qemu-aarch64

Use --legacy for Chromium 131. This checks 10,005 ECDHE pairs, 82,344
independent native field/point comparisons, 1,378 signed-radix64 edges,
31,301 affine cases, and linked-object AAPCS64 ABI/raw-add test suites.
The direct raw-add corpus was additionally run with SM2_RAW_RANDOM=2000,
for 36,828 raw test cases (24,660 mathematical comparisons and 12,168
raw exceptional-contract/ABI checks).

The actual Stable ARM64 run compared the complete cached output of the
independent OpenSSL 3.5.10 oracle generated for the identical Chromium
131 ARM64 corpus. Both input SHA256 (3831cf43...) and full output digest
(d50ed86b...) were checked before emitting the independent oracle transcript,
and tests/run.py then compared every output line. See cached-oracle-provenance.log.
The main script can always run an independently linked fresh oracle as
shown above; cached test-only deterministic scalar output is not necessary
for reproduction and is not distributed as a public blob.

To reproduce TLS 4590 loopback interoperability using the built ARM64
archives, statically compile the existing test peer:

    /path/to/zig-arm-cxx -std=gnu++17 -O2 -DNDEBUG -static \
      -I"$SRC/include" tests/interop/boringssl_peer.cc \
      "$BUILD/libssl.a" "$BUILD/libcrypto.a" -pthread -o "$OUT/arm-tls-peer"

Create an executable wrapper calling QEMU with the ARM binary path and
forwarding its arguments, then run:

    python3 tests/interop/run.py "$OUT/arm-tls-peer.sh" \
      --peer /path/to/openssl-4.0.4/apps/openssl \
      --peer /path/to/tongsuo-8.5.0/apps/openssl \
      --logs "$OUT/private-interop-logs"

The harness verifies actual TLS 1.3 group 4590, fresh handshake, hostname,
certificate chain and an HTTP response for both RSA/ECDSA test certificates.
The full test peer logs may include session/key data and are local only.
Only PASS summaries and negotiated-group assertions are distributed.

QEMU validates AArch64 execution, not physical ARM64 performance. All
public evidence includes only build/config provenance, hashes and test
counts/results, not test session secrets or temporary private keys.
