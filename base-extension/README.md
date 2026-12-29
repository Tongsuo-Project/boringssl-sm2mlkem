# BoringSSL SM2–ML-KEM-768 extension

**Status: engineering candidate, not production-approved.**  This package contains actual two-phase Git patches, local build/test evidence, and a separate **uncompiled** Chromium socket-policy draft. The BoringSSL key-agreement implementation is usable for independent evaluation on exact pinned trees; it is not yet a browser-wide production deployment solution. See `SUPPORT.md` for what was actually executed and what remains outstanding.

## What is implemented

- Internal fixed curveSM2 for ordinary ECDHE, using upstream generic Montgomery field and scalar multiplication code. No new field arithmetic, SM2 signing, SM2 certificate/key encoding, SM3, SM4 or SM2-specific key exchange protocol.
- Explicit opt-in TLS 1.3 group `curveSM2MLKEM768` (4590 / `0x11EE`) on ordinary TLS transport. No new ML-KEM implementation. No linkage to OpenSSL or Tongsuo in the patched BoringSSL. Upstream default group list stays unchanged.
- Client share `SM2 point || ML-KEM-768 public key` (1249 bytes), server share `SM2 point || ML-KEM-768 ciphertext` (1153 bytes), key schedule input `SM2 x-coordinate || ML-KEM secret` (64 bytes). Exact Draft-04 ordering; no extra KDF or framing. Uncompressed fixed-width points and fixed-width big-endian x coordinate.
- TLS 1.2, DTLS and QUIC are excluded. Server handshake hints / handoff for 4590 are refused rather than treated as verified. Ordinary pure SM2 ECDHE is an internal component, **not** a separately registered TLS group 41 or public general-purpose SM2 API.
- Named group configuration/introspection and explicit negotiated group checks. TLS authentication remains independent (tested RSA and ECDSA certificates).

Normative sources and pinned revisions are described in [BASELINE.md](BASELINE.md). The current draft is an individual I-D, not a final RFC. The IANA registry's DTLS status differs from Draft-04; there is deliberately no delivered DTLS support.

## Apply exact patch series

Use an unmodified checkout at one of the `base` hashes in [manifest.json](manifest.json). For example, main at `f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3`:

```sh
git clone https://github.com/google/boringssl.git boringssl
git -C boringssl checkout --detach f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3
python3 scripts/apply_patch.py boringssl --dry-run
python3 scripts/apply_patch.py boringssl
```

The script verifies a clean exact base and existing ML-KEM, preflights the whole series in an isolated index, validates the resulting tree against the manifest, and applies two commits with `git am` (no fuzzy adaptation). Unknown or already modified checkouts are rejected. Do not reuse one textual diff across versions. Chromium 140 is a curve-only optional port, not a full TLS integration target; `apply_patch.py` intentionally rejects it as an incomplete series.

Build and exercise the new test suites using the correct upstream toolchain:

```sh
python3 scripts/test_all_versions.py boringssl --build-root /tmp/sm2-builds
```

For a direct TLS client and server, configure only group 4590 when it is required via `SSL_CTX_set1_group_ids` / `SSL_set1_group_ids`, require TLS 1.3, and confirm `SSL_get_group_id(ssl) == 4590` on the completed connection. The group constant in the patch is `SSL_GROUP_CURVESM2_MLKEM768`. For string configuration the accepted name is `curveSM2MLKEM768`. **Do not infer a new exchange solely from a saved session's group ID.** For rollout or product use, review resumption and early-data policy at the application layer, and ensure application retries also respect the intended policy.

## Independent interoperability reproduction

Build a test-only peer and run it against separately built Tongsuo 8.5.0 and OpenSSL 4.0.4 (paths are examples):

```sh
g++ -std=c++17 -O2 -Iboringssl/include \
  tests/interoperability/boringssl_peer.cc \
  /tmp/sm2-builds/boringssl-main/libssl.a \
  /tmp/sm2-builds/boringssl-main/libcrypto.a -pthread -o /tmp/bssl-peer
python3 tests/interoperability/run.py /tmp/bssl-peer \
  --peer /path/to/tongsuo/apps/openssl --peer /path/to/openssl/apps/openssl \
  --logs /tmp/interop-logs
```

The test creates temporary local RSA and ECDSA certificates, performs authenticated full TLS 1.3 handshakes and ordinary HTTP exchanges over loopback, and checks the actual group on the BoringSSL side. It refuses session reuse. The OpenSSL and Tongsuo programs are independent test references, not dependencies of the patched library. Source/commit records, compiler versions, observed commands and all execution logs are supplied under `logs/`.

For independent EC verification, see `tests/differential/`; the same 65-byte public points and 32-byte ECDHE x coordinates are checked against OpenSSL. Its seeded test scalars are intentionally reproducible, not production randomness. The constant generation script is embedded in the first patch, next to the EC code; it supports `--check`.

## Chromium work

`patches/chromium-159-browser` is a **draft** four-file TCP socket policy adapter against the exact Chromium 159.0.8154.112 sources. It defines Disabled, Compatible and Required modes with a disabled-by-default feature gate. It is not an end-to-end Chromium integration: trusted policy propagation, HTTP pool partitioning, retries, proxy, QUIC routing, full build and browser-level tests remain release blockers. Read [CHROMIUM-INTEGRATION.md](docs/CHROMIUM-INTEGRATION.md) before using or porting.

## Security and performance

[SECURITY.md](SECURITY.md) reviews source-level invariants and release gates. In particular, the changed FIPS module **does not inherit the original module validation**, and release approval requires independent machine-code constant-time assessment; sanitizer, fuzz and functional successes do not justify a claim that side channels are absent. [benchmarks/](benchmarks/) contains preliminary x86-64 measurements and raw data; the VM and concurrent compiles make these unsuitable for production latency forecasts. ARM64, genuine network impairment and production-load evaluation are not covered by those results.

## Contents

- `patches/`: independent Phase 1 / Phase 2 commits per exact version, plus incomplete optional 140 and Chromium browser draft
- `manifest.json`: exact base and patched tree hashes; commit provenance
- `scripts/`: application, build/test and proposed security CI
- `tests/`: independent differential/interop harnesses and local fuzz harness
- `benchmarks/`: reproducible raw measurements and qualification
- `logs/`: actual commands, initial failed attempts and final relevant results (test-only credentials generated locally are never production credentials)
- `docs/`: integration and upstream/license documentation
