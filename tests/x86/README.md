# x86-64 native SM2 kernel evidence

Source worktree: `work/sm2-native-x86`. Base `a63f93eaca9319afe7b02902fe016eda026ade67`; final assembly-only commit `d6873bc4548984420043dbed213902e206d9cc04`; final perlasm SHA256 `e222c164437ce351bab4eefe4078569956779ad15523ea820425a653ecd4f802`.

Source arithmetic and point schedules: gmsm v0.45.6, commit `e7b8b123adf837a441c489f4fdee66c7443c2188`, `internal/sm2ec/p256_common_amd64.s`, `p256_macros_amd64.s`, `p256_asm_amd64.s`. Despite the upstream p256 symbol names, these files implement the SM2 prime field. MIT license is preserved in the BoringSSL perlasm generator. Native field add/sub, Montgomery multiply/square (both BMI2/ADX and legacy MUL variants), Jacobian doubling, incomplete Jacobian and mixed Jacobian/affine additions are ported, with original mathematical instruction schedules, adaptation from Go to C ABI, and a public-count repeated-doubling entrypoint. No NIST P-256 field arithmetic or modulus constants are reused. No new runtime library dependency is introduced.

## Reproducible direct tests

Linux x86-64 host: Intel Xeon Platinum 8573C, GCC 14.2.0, Perl 5.40.1, Python 3. Run with a CPU supporting BMI2 and ADX, since both variants are called directly, independent of runtime capability dispatch:

```sh
./run.sh /absolute/path/to/boringssl
```

The script generates BoringSSL perlasm for Linux ELF, macOS Mach-O, Windows NASM dialect, compiles Linux ELF assembly, creates a local test-only dynamic wrapper, and runs independent Python modular field and affine group arithmetic differential tests:

- Plain canonical inputs including carry/borrow boundaries and 100,000 deterministic random pairs per field operation; independent expected Montgomery results using `x*y/R mod p`; aliased output tested.
- 10,000 independently generated rescaled valid SM2 points plus selected special encodings for native doubling; compared in affine coordinates and with aliases.
- 10,400 point pairs each for native Jacobian and mixed affine addition per hardware variant, including finite equality and opposite-point cases; both alias modes, affine checks, and raw equality return. These are tests of **incomplete** kernels, not the caller's infinity/equality masking policy.
- 1,000 rescaled points for repeated doubling for public counts 0,1,5,6,7 in both hardware variants, equality against repeated single-step native and independent affine calculations, including aliases.

Actual output and commands: `final-direct-test.log`. macOS and Windows **source generation only** was checked; native macOS/Windows assembly/link/ABI execution was not possible in this environment. These tests do not substitute for integrated TLS, differential ECDHE with independent external libraries, sanitizer, unwind ABI, and side-channel review.

## Historical prototype-only benchmark

`field-only-bench.log` and `field-double-bench.log` reflect an earlier isolated prototype (contended CPU 5; 250 paired ECDH operations per curve after 20 warmups, median individual operations). Source harness `ecdh_bench.cc`. The prototype had the previous experimental CIOS fallback and is **not the final integration**. Field-only SM2: 18.35us gen, 128.87us derive; field+double+add/sub SM2: 15.14us gen, 89.42us derive. Each same-run P-256 reference is printed in its raw log. Do not mix these absolute timings with root integration runs on quiet CPU 8. Real final integrated benchmark must supersede these tests.
