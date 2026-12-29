# Baseline source survey

**Snapshot date:** 2026-12-29 (China Standard Time). **Status:** Phase 0 / verified repository checkout and source inspection; this is not a build, interoperability, side-channel, or production-readiness report. Later phases must retain their own results. This document records pristine upstream versions, not the evolving extension branch.

## 1. Pinned repositories

The Chromium revisions below were extracted from the exact Chromium release tags' `DEPS` files using the GitHub file API. In each case the `src/third_party/boringssl/src` dependency is `Var('boringssl_git') + '/boringssl.git' + '@' + Var('boringssl_revision')`. The original host specified in `DEPS` is `https://boringssl.googlesource.com`; checkout used Google's GitHub mirror. Exact source blobs, line numbers, and excerpts are recorded in [`logs/chromium-deps-evidence.log`](logs/chromium-deps-evidence.log).

| Target | Chosen Chromium release tag | Exact BoringSSL commit | Checkout path (relative to workspace) | Checkout verified |
|---|---|---|---|---|
| Older compatibility | [131.0.6778.85](https://github.com/chromium/chromium/blob/131.0.6778.85/DEPS) | `cd95210465496ac2337b313cf49f607762abe286` | `work/boringssl-chromium-131` | Yes |
| Intermediate compatibility (optional) | [140.0.7339.80](https://github.com/chromium/chromium/blob/140.0.7339.80/DEPS) | `0a0009998fa180695f3e2071805dc03c9a5f3124` | `work/boringssl-chromium-140` | Yes |
| Current desktop stable | [159.0.8154.112](https://github.com/chromium/chromium/blob/159.0.8154.112/DEPS) | `7968531b8f882e3ab4c38fac8d8674231f40442e` | `work/boringssl-chromium-stable` | Yes |
| BoringSSL main | [main](https://boringssl.googlesource.com/boringssl/+/refs/heads/main) pinned to [commit](https://boringssl.googlesource.com/boringssl/+/f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3) | `f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3` | `work/boringssl-main` | Yes |

Stable designation: [Chrome Releases December 2026](https://chromereleases.googleblog.com/2026/12/) announced promotion of 159 on December 8 and the December 17 security roll to 159.0.8154.112 on Linux / 159.0.8154.112 or .113 on Windows and macOS. The selected tag is the Linux stable release, not early stable 160, and is not claimed to be the last tag of milestone 159. Chromium 131/140 tags are representative, not claims that all patches in a milestone pin identical dependency commits. Historical variants are testing targets only and must not be interpreted as a recommendation to use old browser security patches in production.

The three release-associated repositories were initialized and fetched independently as depth-1 detached checkouts; no files in the main clone were touched by this operation. Their `git rev-parse HEAD` results matched the exact expected SHA. Logs include actual shell commands and commit metadata: [`fetch-chromium-131.log`](logs/fetch-chromium-131.log), [`fetch-chromium-140.log`](logs/fetch-chromium-140.log), [`fetch-chromium-stable.log`](logs/fetch-chromium-stable.log). The main clone's pristine exact revision and metadata are in [`baseline-main-grep.log`](logs/baseline-main-grep.log).

Representative reproduction command (execute in a fresh, empty directory; substitute the expected revision):

```sh
git init
git remote add origin https://github.com/google/boringssl.git
git -c http.sslCAInfo="$CODEX_PROXY_CERT" fetch --no-tags --depth=1 origin "$REV"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$REV"
git show --no-patch --format=fuller HEAD
```

`CODEX_PROXY_CERT` is the configured trusted CA bundle for this environment; ordinary environments should rely on their own trusted CA configuration. Do not disable certificate verification.

## 2. Normative protocol snapshot

The project uses [draft-yang-tls-hybrid-sm2-mlkem-04](https://datatracker.ietf.org/doc/html/draft-yang-tls-hybrid-sm2-mlkem-04), published December 21, 2026, found to be the latest posted revision at survey time. This is an individual Internet-Draft, not a final RFC. [IANA TLS Supported Groups](https://www.iana.org/assignments/tls-parameters/tls-parameters.xhtml#tls-parameters-8) lists `curveSM2MLKEM768`, decimal 4590 (`0x11EE`), with DTLS-OK=N and a reference to draft -03. Draft -04 includes DTLS 1.3 discussion; the registry discrepancy is recorded, and no DTLS support is claimed. TLS 1.3 over TCP is the initial deliverable; QUIC/DTLS require explicit policy plus independent testing. No proprietary compatibility encodings are planned.

Curve parameters: [RFC 8998](https://www.rfc-editor.org/rfc/rfc8998.html), especially section 3.2.1. KEM: [FIPS 203 ML-KEM](https://csrc.nist.gov/pubs/fips/203/final). TLS handshake/key_share/HRR: [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html).

| Value | Encoding and size |
|---|---|
| Client key exchange | SM2 ECDHE uncompressed public point (65) followed by ML-KEM-768 encapsulation key (1184): 1249 octets |
| Server key exchange | SM2 ECDHE uncompressed public point (65) followed by ML-KEM-768 ciphertext (1088): 1153 octets |
| Input to TLS key schedule | SM2 ECDHE shared x-coordinate (32) followed by ML-KEM-768 shared secret (32): 64 octets |
| Point and coordinate representation | `0x04 || X || Y`; fixed-width 32-octet big-endian coordinates; shared x-coordinate fixed-width big-endian, including leading zeroes |

There are no hybrid-internal length prefixes and no additional KDF. In contrast, upstream `X25519MLKEM768KeyShare` writes the ML-KEM component first in its key shares and shared secret; do not duplicate its ordering for SM2. Invalid lengths, malformed/invalid SM2 points, failed ML-KEM public-key checks or ECDHE rejection are handled with the applicable TLS `illegal_parameter` semantics, rather than silently retrying another group. ML-KEM implicit rejection must continue normally with its pseudorandom replacement secret, and must not produce an additional distinguishable ciphertext-validity alert. Distinguish internal allocation/RNG errors from peer-input errors. No new implementation of ML-KEM is necessary.

## 3. Source survey and version deltas

The source survey was performed against **the pinned Git tree object**, rather than the working copy, using `git grep -n` and `git ls-tree`; a locally modified worktree cannot alter these results. See complete matching lines in [`logs/source-survey-main.log`](logs/source-survey-main.log), [`logs/source-survey-chromium-stable.log`](logs/source-survey-chromium-stable.log), [`logs/source-survey-chromium-140.log`](logs/source-survey-chromium-140.log), and [`logs/source-survey-chromium-131.log`](logs/source-survey-chromium-131.log). Main's file tree and EC-path survey are recorded in [`logs/baseline-main-grep.log`](logs/baseline-main-grep.log).

The exact `SSL_GROUP_X25519_MLKEM768` symbol and textual Go/Rust group names were searched across the repository. The narrower search for pre-existing SM2/4590 groups (`curveSM2|SM2MLKEM|NID_sm2|SSL_GROUP_.*SM2|0x11ee`) returned no matches in `ssl`, `crypto/obj`, and `include/openssl` of the four pristine revisions. This is a recorded search, not a proof that every possible spelling or numeric representation is absent.

All four revisions contain `ssl/ssl_key_share.cc`, `ssl/internal.h`, `ssl/extensions.cc`, `ssl/ssl_lib.cc`, `include/openssl/ssl.h`, `include/openssl/ec.h`, `include/openssl/mlkem.h`, the `crypto/ec`, `crypto/obj`, `crypto/fipsmodule/ec` directories, and the Go TLS test runner. All contain a usable upstream `X25519MLKEM768KeyShare`, `SSL_GROUP_X25519_MLKEM768 = 0x11ec`, and upstream ML-KEM-768 calls (`MLKEM768_generate_key`, `MLKEM768_parse_public_key`, `MLKEM768_encap`, `MLKEM768_decap`), with public key size 1184. Do not modify existing KEM implementations.

| Surface | 131 | 140 | Stable/main |
|---|---|---|---|
| EC implementation include files | `ec.c.inc`, `ec_montgomery.c.inc`, other `.c.inc` | C++ `.cc.inc` variants | C++ `.cc.inc` variants |
| KeyShare `Array` allocation | `Init` | `InitForOverwrite` | `InitForOverwrite` |
| Existing named-group count | 7 entries, including P-224 and legacy X25519Kyber768Draft00 | 6 entries, includes legacy X25519Kyber768Draft00 without P-224 | 6 entries, no legacy Kyber; includes pure ML-KEM-1024 |
| `kNumNamedGroups` and static assertion | Not present | Not present | `ssl/internal.h` count of 6; `ssl/ssl_key_share.cc` static_assert and `InplaceVector` capacities |
| Group classification | Switch-based `is_post_quantum_group` | Switch-based | Predicate includes X25519MLKEM768 and MLKEM1024 |
| Default selection structure | Earlier layout | Earlier layout | `DefaultSupportedGroupIds()` in `ssl_key_share.cc` default X25519MLKEM768, X25519, P-256, P-384 |

### 3.1 EC implementation

Main has `crypto/fipsmodule/ec/builtin_curves.h`, `ec.cc.inc`, `ec_montgomery.cc.inc`, `felem.cc.inc`, `scalar.cc.inc`, `simple_mul.cc.inc`, and `oct.cc.inc`, as well as `make_tables.go`, the existing table generation tooling. `EC_GROUP_new_curve_GFp` and `EC_GROUP_set_generator` enable a custom-group verification prototype. Internal `EC_GROUP` construction uses `DEFINE_METHOD_FUNCTION`, `ec_group_init_static_mont`, and Montgomery field/scalar constants. P-224 uses the generic `EC_GFp_mont_method`; P-256 explicitly dispatches into `EC_GFp_nistz256_method` or `EC_GFp_nistp256_method`. SM2 must not use the latter P-256-specific methods/tables for its different field and order. This establishes the candidate reuse path, not a constant-time proof; it requires dedicated examination of generic field reduction, scalar multiplication, and affine-coordinate conversion across all selected architectures.

Expected modified files for Phase 1 (the exact patch may narrow this list):

- `crypto/fipsmodule/ec/builtin_curves.h` (generated SM2 field/order/point Montgomery constants), `crypto/fipsmodule/ec/make_tables.go` or a compatible deterministic generator.
- `crypto/fipsmodule/ec/ec.c.inc` (131) or `ec.cc.inc` (others), with an internally accessible fixed SM2 group using the generic method; internal declarations in `crypto/fipsmodule/ec/internal.h` or an equivalent scoped internal header.
- `crypto/fipsmodule/ec/ec_test.cc` and new independent vectors/differential tests.
- Keep X.509 and ECDSA curve acceptance unchanged (`crypto/ec/ec_asn1.cc`, EVP/EC, service indicator). If object identifiers are needed, review their complete impact rather than extending certificate parsing by accident.

Main's existing `ECKeyShare` generates a private scalar via `BN_rand_range_ex(..., 1, EC_GROUP_get0_order(group_))`, computes public key using `EC_POINT_mul`, writes uncompressed encoding using `EC_POINT_point2cbb`, checks the uncompressed marker and uses `EC_POINT_oct2point` before multiplication, and pads the resulting affine x-coordinate using `BN_bn2bin_padded`. These semantics are an appropriate starting point for the SM2 ECDHE path; check the exact size and group/point validity, secret lifetime, and error mapping. A cofactor of one and prime group order mean that an on-curve, non-infinity point belongs to the prime-order group; no extra subgroup multiplication is necessary under these parameters. This does not eliminate point-format/range/equation checks.

### 3.2 TLS KeyShare and NamedGroup integration

Main's direct symbol matches include `include/openssl/ssl.h`, `ssl/ssl_key_share.cc`, `ssl/extensions.cc`, `ssl/ssl_lib.cc`, `ssl/test/fuzzer.h`, `include/openssl/ssl_deprecated.h`, and `rust/bssl-tls/src/config.rs`. Additional textual group-name matches include object definitions and test-runner surfaces; complete results are in the logs. Not every X25519 mention is a site to modify (e.g. default/policy groups must remain unchanged unless deliberately configured).

| Function / surface (main baseline) | Role and required review |
|---|---|
| `ssl_key_share.cc`: `X25519MLKEM768KeyShare`, `ECKeyShare`, `kNamedGroups`, `SSLKeyShare::Create`, `ssl_*_to_group_id` | Add SM2-specific hybrid composition, group factory, exact name mapping, preserve existing groups. |
| `ssl/internal.h`: `kNumNamedGroups` | Update count/static assertion and resulting capacities where present. Older baselines differ. |
| `include/openssl/ssl.h`: Supported Group constants and configuration/query API | Register 4590; validate numeric ID, string/NID API compatibility. No default enablement. |
| `crypto/obj/objects.txt`, `obj_mac.num`, `obj_dat.h`, `include/openssl/nid.h` | Existing X25519MLKEM768 has an NID with **no** ASN.1 OID. If an NID is needed for the hybrid group, follow this approach; run `go run objects.go` in `crypto/obj` to regenerate instead of hand-editing generated NID tables. Avoid using `NID_undef` ambiguously in a NID-to-group mapping. |
| `ssl/extensions.cc`: `is_post_quantum_group`, `tls1_get_shared_group`, `tls1_check_group_id`, `ext_supported_groups_add_clienthello` | Classification controls TLS < 1.3 exclusion on server/group checking/advertising. Add 4590 without removing current exclusions. TLS1.3 alone does not distinguish TCP from QUIC/DTLS; unsupported transports must be prevented explicitly and tested. |
| `ssl/extensions.cc`: `ssl_setup_key_shares` | Main picks one PQ and one classical initial share by default; override for HRR, server hints and caller-selected shares. This means classifying 4590 as PQ is also necessary for initial-share policy and avoiding unnecessary two-hybrid ClientHellos. |
| `ssl/ssl_lib.cc`: group configuration, `DefaultSupportedGroupIds` use, group metadata getter, compliance policies | Keep Disabled default identical; ensure setting groups by name and ID works. Do not silently extend existing compliance/FIPS policy lists. |
| `ssl/tls13_client.cc`, `ssl/tls13_server.cc`, `ssl/ssl_session.cc` | HRR and server selection use generic GroupID paths; review transcript/state and resumption. The public `SSL_get_group_id` reads recorded session group ID; historical group metadata alone does not prove fresh key exchange on PSK-only resumption. |
| `ssl/handoff.cc` | Main serializes feature group IDs from `NamedGroups` and TLS 1.3 hints as a group ID, opaque ciphertext and opaque secret. New group may affect handoff feature intersection, hint validity and compatibility; test or explicitly reject unsupported modes. Existing hybrid does not provide the same private-key serialization method as ECKeyShare. |
| `ssl/test/runner/{common.go,key_agreement.go,curve_tests.go,...}` | Independently model group 4590 and wire/alert semantics in the test runner; add positive, HRR, negative, and policy tests. `ssl/test/fuzzer.h` has a configured group list and should be extended for relevant test coverage without modifying production defaults. |
| Rust and generated metadata | Do not enable new groups in existing production policy by default; determine whether typed APIs need a new named-group variant. |

Expected Phase 2 changes are thus localized to GroupID and name registration, keyshare construction, post-quantum classification, optional explicit transport gating, group-count adaptation, generated object data as necessary, and tests. No need to change the TLS 1.3 key schedule or introduce a KDF.

### 3.3 Chromium integration scope

Chromium source tags were examined for `DEPS` only in this phase. Full network-stack investigation and integration are pending, not assumed complete because BoringSSL builds. The preferred design is caller-side feature/policy configuration with default Disabled and unchanged existing certificate validation. Later work must identify real Chromium version-specific group selection and client-keyshare APIs in the pinned Chromium trees; provide Required enforcement that verifies a fresh group-4590 exchange and does not silently permit historical PSK-only session metadata. Explicitly specify behavior of session tickets, early data, HRR, and HTTP/3/QUIC separately.

## 4. Phase 0 acceptance and remaining gates

- [x] Determine exact normative draft and registry snapshot, including DTLS discrepancy.
- [x] Read actual Chromium `DEPS` for three selected browser tags.
- [x] Fetch and verify all three release-associated repositories; verify main exact commit.
- [x] Inspect prerequisite ML-KEM APIs, source layout, hybrid matching references, configuration, generic EC and handoff paths.
- [ ] Compile and run tests of each patched baseline (Phases 1, 2, 4 and 6).
- [ ] Run independent SM2/OpenSSL/Tongsuo differential and interoperability tests, not merely loopback tests.
- [ ] Validate Chromium configuration and actual HTTPS over TCP, plus explicit unsupported transport behavior.
- [ ] Complete sanitizers, fuzz, timing/machine-code and architecture-specific safety review, benchmarking, and documentation.

A modified BoringSSL build is not covered by the upstream module's existing FIPS validation unless independently confirmed. The presence of an implementation or passing functional tests cannot establish constant-time security or production readiness. Unverified functions will remain explicitly marked in the final delivery matrix.
