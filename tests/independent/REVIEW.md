# Independent SM2 native backend review and differential tests

This directory contains **test-only** review material, not a production cryptographic implementation, side-channel proof, or external security certification. Architecture-specific native performance is outside these correctness tests.

## Reproduce

Run from this directory with a built BoringSSL source tree and its exact libcrypto archive, e.g.:

```sh
SRC=../sm2-native-integration
LIB=$SRC/native-build/libcrypto.a
g++ -std=gnu++17 -O2 -DNDEBUG -I"$SRC/include" -I"$SRC" \
  native_review_runner.cc "$LIB" -pthread -ldl -o integrated-runner
python3 native_review.py ./integrated-runner --random-field 10000 --random-point 100 --save integrated.log
OPENSSL_ia32cap=:~0x80120 python3 native_review.py ./integrated-runner \
  --random-field 1000 --random-point 10 --save integrated-nohw.log

g++ -std=gnu++17 -O2 -DNDEBUG -I"$SRC/include" -I"$SRC" \
  affine_review_runner.cc "$LIB" -pthread -ldl -o affine-integrated-runner
python3 affine_review.py ./affine-integrated-runner
OPENSSL_ia32cap=:~0x80120 python3 affine_review.py ./affine-integrated-runner
```

The feature override **only masks** BMI2, ADX, and AVX2; never force-enable instructions absent on the CPU. The same test software can be built on real ARM64. These tests exercise the actual selected BSSL group operations, not a separately reimplemented candidate.

`native_review.py` uses independent Python integer and affine arithmetic, canonical RFC 8998 SM2 parameters, and raw canonical Montgomery residues. Counts include carry edges, aliased and in-place operations, input canary/const preservation, point-at-infinity with arbitrary X/Y, equal/opposite points with projective rescaling, scalar zero and n-1...n-64, signed base-window boundaries. It verifies every finite output lies on curve, not merely one coordinate or agreement between implementations. Full test: 245,784 operations. Smaller fallback test: 82,344 operations. These counts are *operations*; they do not replace a separate 10,000-case ECDHE differential run.

`affine_review.py` checks full and partial affine conversions and batch conversion, including unexpected mutation of inputs/otherwise omitted outputs. It exercises the actual field inversion used by the public-coordinate/ECDHE path. Each run has 31,301 deterministic cases.

Direct Linux x86 SysV ABI probe for the eight field / doubling functions:

```sh
ar p "$LIB" sm2-x86_64-asm-linux.S.o > integrated-sm2-x86.o
g++ -std=gnu++20 -O2 abi_test_x86_native.cc abi_x86_64.S integrated-sm2-x86.o -o abi_x86_native
./abi_x86_native
```

The ABI check is independent of arithmetic tests: it verifies preservation of callee-saved GPRs and stack usability, guard words, in/out pointer alias cases. `abi_aarch64.S` provides a test-only analogous AAPCS64 probe (x19-x29 and d8-d15 preservation), not yet run on native ARM64.

## Mathematical and integration invariants

* Correct prime p = FFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF, a = -3; Montgomery R=2^256; reduction coefficient n0 = 1 since the least word of p is -1 modulo 2^64. All native field outputs must be canonical residues in [0,p); no P256-specific field constants, point tables or modular arithmetic are valid for SM2.
* SM2 is prime-order with cofactor 1; validated finite on-curve external peer points lie in the intended subgroup. Infinity must still be rejected at the ECDHE boundary. This review does not change point decoding or validation.
* Upstream generic secret variable-base multiplication uses *unsigned* width-5 digits, so the finite equal-point exception in its incomplete addition formula cannot occur: every accumulated high prefix times 32 is in [0,n), incoming digit is in [0,31], prefixes do not exceed the secret scalar < n, and a nonzero prefix is a multiple of 32. Precomputation similarly never adds the same nonzero multiple with itself since odd j >= 3. Infinity is masked, and branches depend only on iteration index/pointer identity or the mathematically excluded exception.
* **Do not blindly port signed width-5 P256 variable-base recoding.** SM2 n mod 32=3 (P256 n mod32=17). For k=n-6, a balanced radix32 recoding has last digit -3 and prior coefficient n-3 (a multiple of 32). These are equal modulo n, so an incomplete addition or one whose equal-point path branches leaks or fails. This exact scalar and many adjacent ones are tested. A different window width and exact proof of excluded exceptional inputs, or a complete constant-time addition, is mandatory before changing unsigned generic recoding.
* Existing signed radix128 precomputed generator multiplication needs its separate proof: for row power M=2^(7i), the prior coefficient A is in [-M/2,M/2-1], the next B=d_i*M with |d_i|<=64. For i <=35, |A±B|<n. At final i=36, M=2^252 and d_i<=16. A+B equals s<n; for d_i<=15, B-A<=15.5M<n; d_i=16 requires A<0 and B-A>2^256>n, <2n. Thus finite equal/inverse points are excluded at every row for canonical s in [0,n). This review also tests final carry / base-window edges.
* Native x86 requires both ADX and BMI2 before using MULX/ADCX/ADOX; CPU feature branching is public. The accompanying nohw path executes when either is unsupported. ARM64 field code uses base ISA integer multiply/add with fixed control flow.
* Native point kernels marshal compact 3x4-limb arrays, not reinterpret BSSL's EC_JACOBIAN/EC_FELEM (which reserve extra limbs for larger curves). Public fixed-size stack copies preserve alias safety and field boundaries.
* x86 point doubling / field native code audited as emitted machine instructions: straight-line kernels, fixed-offset buffers and stack locations, no indexed memory loads/stores, only RET transfer. See `x86-opcode-audit.log`. This **does not** establish microarchitectural timing safety, compiler behavior for all C++ builds, or correct operation for faulted/noncanonical internal data.
* Existing generic arithmetic should stay available for OPENSSL_NO_ASM / OPENSSL_SMALL / non-native platforms. Do not use successful x86 native tests as proof on ARM64, macOS, Windows, fallback builds, or other baselines. The patch changes FIPS module cryptographic implementation and cannot inherit an upstream validated FIPS claim.
* Stack temporaries in existing EC arithmetic and new field/doubling operations are secret-derived; their lifetime/clearing follows upstream internal patterns. This review has not established a stronger explicit stack-erasure guarantee. TLS key lifecycle and cleanup likewise need their own integrated audit.

## Actually observed

- Prior experimental generic fallback: 245,784 field/point comparisons passing, logs `baseline-nohw.log`.
- x86 native field candidate: 245,784 default plus 82,344 nohw comparisons passing, logs `x86-field*.log`.
- x86 candidate with native point doubling: full 245,784 and forced fallback 82,344 comparisons passing, logs `x86-double*.log`.
- Direct ABI suite for native doubling + field candidate: all eight entrypoints pass, `x86-double-abi.log`.
- Current native integration's affine path: 31,301 default and 31,301 feature-masked comparisons passing, identical SHA256 input/output streams, logs `affine-integrated*.log`.
- Generated Windows x86 assembly includes prologue/stack/register SEH unwind metadata from perlasm; no native Windows compiler/runtime or unwind test performed.
- ARM source review: 208-byte point-double frame maintains 16-byte alignment, saves x19-x26 and x29-x30, x18 unused, caller argument reads precede corresponding output writes. No native ARM runtime or timing/ABI tests in this environment.
- No Valgrind executable/header available here. Functional tests, branch/index audit and source-level mathematics are not a complete CT certification, sanitizer run, fuzzing campaign or penetration assessment.

- Actual integration `native-build/libcrypto.a` (SHA256 207a68d4b04307533a59400dcae3f4a0bd16a7b54ced4f19f8c7b56f699bae41, based on checkout 5096ba61cdd6c375d4ec06a3e4e7dd5acf63bed8 plus working-tree native changes): 245,784 default and 82,344 feature-masked field/point comparisons PASS; raw output hashes match prior baseline. Logs `integrated.log` / `integrated-nohw.log`. Its extracted Linux x86 native object fed directly into ABI suite also passes all 8 entrypoints (`integrated-abi.log`).
- `abi_test_arm_native.cc` is the companion ABI driver for real Linux ARM64 (C++ syntax checked; no native execution).

### Later additions: raw point-add and ARM emulation

`raw_add_review.py` / `raw_add_review_runner.cc` independently test direct *incomplete* point-add entrypoints (full Jacobian + mixed affine), not their production wrappers. Distinct valid finite pairs are checked after affine conversion; equality/infinity exceptions only check contract equality flags, canonical residues, memory guards and ABI, since the production caller must handle those cases. Random projective Z, opposite points, alias modes are included. For mixed ARM, equality is not returned by the raw function (the caller must mathematically exclude finite equality). X86 ADX: 36,828 pass, of which 24,660 mathematical point comparisons and 12,168 raw exceptional flag/range/ABI checks (`raw-add-x86-adx.log`).

After a separate cross-toolchain/QEMU installation became available, the earlier point-double-stage ARM integrated archive (SHA256 88d852f78245e53b4ee403097f9c1540ebb532722dedd5b3c4415309503fdcaf) was cross-linked into static AArch64 test runners. QEMU user-mode emulation tests actual ARM instruction semantics, not native CPU timing, side-channel behavior, OS-native ABI or performance. All five native field/doubling entrypoints pass the AAPCS64 callee-saved register / stack / aliases check under QEMU (`arm-integrated-abi-qemu.log`). 31,301 integrated affine conversion cases pass under QEMU (`arm-affine-integrated-qemu.log`), identical output hashes to x86. No native ARM64 system was available.
- Earlier ARM point-double-stage archive field/point run passed 82,344 QEMU comparisons (`arm-integrated-qemu.log`) with exact raw output SHA matching the earlier x86/baseline.
- Raw addition x86 nohw: 36,828 pass, exact output hash same as ADX (`raw-add-x86-nohw.log`).
- Raw addition ARM QEMU: 9,828 pass (6,660 mathematical point comparisons, 3,168 exceptional cases), `raw-add-arm-qemu.log`.
- Final packed unsigned-radix32 integration, exact x86 archive SHA256 be0ba00e6fdbeb18ee7bc1f9c9f6a2cd468f650ed8fb0ef9be56ebbbd3220da0 and ARM archive SHA256 063543bf54327fbd0d8d57783c4e77b27cc830da21507dedff5a78d7c65ffc88: 82,344 operations each in native x86 default, x86 CPU-feature masked, and ARM QEMU; total 247,032 operations. All three raw outputs share SHA256 33b2858762b2b6a9969d4baac120bf8ac794dbe38e07c56ea6a2d92ab4e47cb3. Since the point-add arithmetic uses a different (but equivalent) projective formula, that raw hash is not expected to equal the earlier stage. Logs `final-x86.log`, `final-x86-nohw.log`, `final-arm-qemu.log`. The final x86 archive's emitted asm object SHA256 19de6125c041543e3cdfda9d4bf8ff7f1b441e63c7cacf9f3e61d5c533f6479d equals the object used by the direct raw arithmetic/ABI/opcode suite. The final ARM archive's .text and .rodata match the raw direct QEMU test object byte-for-byte and all 14 normalized text relocations match.
- Updated x86 raw opcode audit (`x86-raw-opcode-audit.log`) shows fixed-address, straight-line point addition and field operations. Single-double entry branches unconditionally to double_n; double_n loops on public round count. This audit is structural, not a proof of absence of timing leakage.

### If later adopting signed radix64/high-to-low

For exactly d_i=u_i+c_(i-1)-64*c_i, with c_i=[u_i>=32], c_-1=0, c_42=0 (u_42<=15 for 256-bit scalar), telescope the high coefficient H_i = floor(s/64^(i+1))+c_i. Before each step A=64*H_i, B=d_i in [-32,32]. For i>=1, A<=floor((n-1)/64)+64 << n; whenever both operands are finite nonzero, A>=64>|B| and 0<A±B<n. At i=0, A+B=s<n, A is divisible by 64 and A<=n+29. Equality of two nonzero points would mean A-B is a multiple of n; since 0<A-B<2n, it must equal n. For B>=0, A-B=s-2B<=s<n, impossible. For B<0, (A-B) mod64 = -B in [1,32], but n mod64=35. Inverse is impossible for nonzero operands since A+B=s<n, >0. Do not assume A<n at the final digit (e.g. s=n-1 gives A=n+29); the congruence proof is essential. This proof is specific to exact recoding, canonical scalars, prime-order curve points, and proper infinity masks. It is not an assertion for arbitrary signed windows or internal noncanonical inputs.

### Final signed radix64 / compact generator revision

Checkout 7e8fa45e6008cb8e8ab4cad47e53a09c546755af. Exact x86 archive SHA256 8c51eb4716de1c32e983ced5099d33dd0fa34f25e5475a8861a25a829c1252c8; exact ARM archive SHA256 cb5df2750a9236e8b99bf206e8c8d370fdce67a916345728a0a8405ed51b775b. Native assembly objects are byte-identical to those already tested in the final unsigned-radix32 integrated archive (x86 19de6125..., ARM 4b3903d7...), because this revision changes packed C++ scalar selection, windowing and generation overhead rather than arithmetic kernels.

Signed-radix64 proof above reviewed against actual code: public fixed 6-bit window extraction, carry is bit at offset−1 (except initial low window), top bit252 zero-extends to 4 significant bits, magnitude 0..32; constant-time negation and masked infinity retained.

Targeted extra test `signed_window_review.py` stresses 1,378 variable scalar cases across all six-bit windows, digits 0,1,30,31,32,33,62,63, both carry values, varied upper prefixes, and n−1 through n−129. It also checks exact signed recoding and finite equality/inverse exclusion mathematically per generated scalar. All 1,378 comparisons pass independently on x86 default, x86 feature-masked, and ARM QEMU, with identical raw output hash 68d8f33b29ec8800d07eab0d3b20a333bea25461a8918ef408f960656a41d7da, logs `signed6-x86-targeted.log`, `signed6-x86-targeted-nohw.log`, `signed6-arm-targeted-qemu.log`.

The 82,344 boundary suite passes on both x86 default and feature-masked paths, logs `signed6-x86.log`, `signed6-x86-nohw.log`, identical raw output SHA ca43a8c59e26ba610bb2aa414352d1067ce3556e0522608700909096931b3c6e. Raw projective coordinates differ from the prior unsigned recoding's output as expected; each point independently checked after conversion to affine.
- Final ARM integrated signed6 QEMU boundary suite likewise passed all 82,344, exact same raw hash ca43a8c59e26ba610bb2aa414352d1067ce3556e0522608700909096931b3c6e as both x86 runs (`signed6-arm-qemu.log`). Signed6 final independent total 247,032 field/point operations + 4,134 targeted scalar operations across all three runtime configurations. No native ARM performance measurements or full timing-leak certification.
