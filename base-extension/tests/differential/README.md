# Independent SM2 ECDHE differential verification

This driver compares separately linked processes, not two paths through the same crypto library. The reference is a system OpenSSL with curveSM2 (here 3.5.10). No reference library is linked into the BoringSSL adapter.

```sh
g++ -std=c++17 -O2 tests/differential/sm2_ecdh.cc -lcrypto -o /tmp/sm2-reference
g++ -std=c++17 -O2 -DSM2_BORINGSSL -I"$BSSL/include" -I"$BSSL" \
    tests/differential/sm2_ecdh.cc "$BUILD/libcrypto.a" -pthread -o /tmp/sm2-bssl
python3 tests/differential/run.py /tmp/sm2-bssl /tmp/sm2-reference --count 10000
```

For Chromium 131's C-ABI internal curve accessor also specify `-DSM2_BORINGSSL_LEGACY` when compiling the BoringSSL adapter. Stable and main use the namespaced accessor. Use the exact corresponding patched tree and static archive paths.

The driver sends a reproducible sequence of 10,000 pairs of test scalars (plus 5 boundary cases) to both programs. It compares both encoded public points and the 32-byte x-coordinate of the independently calculated ECDHE secret, requires both honest sides to agree, and checks output widths and leading-zero coverage. The `random.Random` generator is deliberately reproducible and must never be used for production private keys. Results, inputs/outputs hashes and command logs are in `logs/`. A 1,000-random compatibility subset was also run on each release adapter. The production RNG test path is separately exercised in real TLS handshakes, not inferred from fixed-vector testing.
