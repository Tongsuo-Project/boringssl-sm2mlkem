# Native SM2 cross-version validation notes

The following review concerns the cryptographic backend port and the actual generated Linux objects, not a production assurance statement. Main and Stable are C++ source versions; Chromium 131 has a legacy C EC_METHOD representation. The public TLS group remains 4590 and the original group configuration remains opt-in. No new external crypto runtime is used.

## Port invariants checked

- The two ported Montgomery moduli, fixed-base tables, and generated assembly are SM2-specific. P-256 table selection and coordinate packing are reused only as modulus-independent operations; P-256 field constants, point formula kernels, or generator table are not used for SM2.
- Stable's ec_montgomery.cc.inc, felem.cc.inc, simple_mul.cc.inc, table header, generation Python and two perlasm files have byte-for-byte parity against the final main candidate. Stable changes local assembly declarations because its baseline lacks the later DECLARE_ASM_FUNCTION macro.
- For the legacy 131 representation the native field and point wrappers use C linkage and C syntax. The separate review adapter dispatches multiplication/squaring through the actual EC_METHOD function pointers rather than reimplementing them. Canonical scalars and four-word packing still gate SM2's own dedicated code path.
- The independent signed-window corpus explicitly checks the scalar recoding and excluded finite equal/inverse exceptional cases, including values (n-1) through (n-129). The native raw point-add is incomplete by design, so its equal-point branch is not interpreted as a complete-add implementation. Correctness/security depends on the integrated caller's proved preconditions and infinity masking; see the main independent review for the detailed signed-radix64 proof.
- Comparing the cross-assembled Linux AArch64 objects from all three versions found identical .text (4316 bytes), .rodata (32 bytes) and 14 normalized relocations. Whole ELF object hashes differ because of path-dependent build/debug metadata. The review does not infer Windows/macOS native ABI, behavior, or performance from Linux QEMU.
- The target assembly is selected in the local BoringSSL build. The x86 feature predicates require ADX and BMI2 jointly before selecting optimized instructions, and the existing no-ASM/SMALL fallback stays available. No protocol-level assembly negotiation or peer OS inference exists.
- Group-specific selection occurs only for the internal immutable SM2 group, not for P-256. ECDHE point decoding, coordinate and on-curve checks, infinity rejection and ML-KEM encoding/implicit rejection remain those of the original phase-2 patch. Positive differential checks are not substitutes for malformed input and TLS regression coverage.

## Boundaries

A cross-compiled AArch64 archive and QEMU execution are instruction-semantics validation only. CPU time under QEMU is not native ARM64 timing, and does not demonstrate the target latency requirement. x86 feature-masked timing likewise needs its own performance budget. Full Chromium builds across all intended OS/ABIs, real ARM64 benchmarking, comprehensive final-target sanitizer/fuzz campaigns, constant-time machine-code/side-channel audit and independent production signoff remain release gates. The existing FIPS validation cannot be inherited by this modified implementation.

See the per-configuration logs for exact commit/tree and archive hashes, test counts, independent oracle and actual results.

## Observed native port results for the selected two final candidates

| Configuration | ECDHE differential cases | arithmetic/point cases | signed-window edges | affine conversions | TLS 4590 loopback |
|---|---:|---:|---:|---:|---:|
| Stable 50a0635 x86-64 (ADX/BMI2) | 10,005 | 82,344 | 1,378 | separate review | 10/10 |
| Chromium 131 f8b562e x86-64 (ADX/BMI2) | 10,005 | 82,344 | 1,378 | separate review | 10/10 |
| Stable 50a0635 ARM64 (QEMU) | 10,005 | 82,344 | 1,378 | 31,301 | 10/10 |
| Chromium 131 f8b562e ARM64 (QEMU) | 10,005 | 82,344 | 1,378 | 31,301 | 10/10 |

Each deterministic ECDHE corpus contains 10,000 random generated scalar pairs and five edge pairs; the output includes 38 leading-zero shared secrets per run. Stable ARM64 reused the complete independent OpenSSL reference transcript generated during the Chromium 131 ARM64 run, checked identical test corpus SHA256, and compared all bytes. Both ARM64 targets independently passed the same Python field/point, signed-window and affine corpus, linked-object ABI probes and 36,828 raw point-add/ABI probes each. Native x86 actual archive .text (49,275 bytes), .rodata (32 bytes) and 268 normalized relocations are identical across three versions. For 131 ARM64 the final clean-source incremental rebuild produced byte-identical libcrypto; libssl was rebuilt and all TLS interop cases rerun before the final archive hash was recorded. No timing measurement under QEMU is used as performance evidence.

These results cover source revisions Stable 50a0635 and 131 f8b562e only. Any alternative optimized revision must carry its own source and binary hashes and rerun the integrated tests.

## Reproduction

[Multi-version matrix](VERSION-PORTS.md) · [Cross-architecture evidence and reproduction guide](../logs/version-ports/cross-architecture/REPRODUCE.md) · [Portable native validation harness](../tests/independent/validate_native_port.sh) · [Legacy 131 test adapter](../tests/independent/native_review_runner_131.cc).
