# Constant-time machine-code spot check (main, provisional)

**Evidence tier:** manual, narrowly scoped inspection of a relocatable
archive member from one Release build. Not a full binary audit, dynamic
constant-time test, compiler equivalence proof, or timing-leak assessment.

## Scope and reproduction

- Patched main HEAD: `990436f92f49f5817bcc062e472b269a02057c97`.
- Upstream base: `f24cd3c` (full upstream revision in BASELINE.md).
- x86-64 VM, GCC 14.2.0, GNU binutils 2.44, CMake Release (`-O3 -DNDEBUG`).
- Artifact: `work/build-main/libcrypto.a`. SHA-256 and extracted member hash,
  symbol table, instructions and relocation records are in
  `logs/main-ct-spot-check.txt`.
- Reproduce with the same build configuration:

```sh
ar p work/build-main/libcrypto.a bcm.cc.o > bcm.cc.o
nm -S -C --defined-only bcm.cc.o
objdump -drwC --start-address=0x45130 --stop-address=0x4565b bcm.cc.o
objdump -drwC --start-address=0x45060 --stop-address=0x4512c bcm.cc.o
```

Addresses are **object-relative and specific to this artifact**; discover them
again with nm for another build. The log includes the remaining commands.

## Observations

| Path | Observed in this artifact | Qualification |
|---|---|---|
| SM2 group initialization | `EC_group_sm2_init` references `EC_GFp_mont_method_init`; generic base multiplication symbol redirects to `ec_GFp_mont_mul` using the group's generator. | Matches static group source and method table; not a trace of every runtime dispatch or CPU backend. |
| Scalar bit extraction | `ec_GFp_mont_mul` around 0x4540f–0x454d4 extracts five bits using word loads, shifts and masks; bounds branches compare public bit position against group order width. | Scalar values remain secret; public loop position/group width governs loads. |
| Table search | Around 0x454f0–0x45521 the table pointer advances exactly 0xd8 bytes, loop counter increments and is compared with 0x20. The digit is used to form an equality mask via XOR, subtract, NOT, AND and arithmetic shift. Selector called on every table entry. | No digit-indexed load or digit-dependent branch observed in this specific loop. |
| Point selector | `ec_point_select` 0x45060–0x4512c loads both inputs, selects with XOR/AND/XOR, and repeats for each X, Y, Z limb. Loop branches compare public group field word width. | No conditional branch on selection mask in this inspected function. |
| Scalar generation/conversion | `BN_rand_range_ex` stores the public maximum's width into the output and clears sign, on success. `ec_bignum_to_scalar` uses width checks and a constant-time comparison function call, then a branch on range validation. | The existing Generate path samples valid scalars with fixed width. Rejection sampling can take a variable number of draws; this is not a claim of constant runtime for RNG or arbitrary invalid BIGNUM input. |
| Fixed-width x export | Source passes 32-byte padded x through `ec_felem_to_bignum` -> fixed-size `BN_bin2bn` -> `BN_bn2bin_padded`. Disassembly shows `BN_bin2bn` width assigned from length and `bn_words_to_big_endian` byte loop governed by input/output widths. | Padded export includes a fit check, whose successful result is invariant for a 32-byte field element; no claim for arbitrary-width BIGNUM or compiler/architecture variants. |

The generic multiplication loop does contain branches. Source indicates
precomputation trip counts, digit extraction positions, doubling schedules and
the first-window accumulator state are public; do not describe the entire
function as branch-free. The inherited point-add routine contains a
nontrivial-double case. For a valid finite peer point of prime order, the
nonzero accumulated prefix times the window radix is distinct from a nonzero
next digit (smaller than that radix), and the completed scalar is less than n.
This is a source-level argument for the intended scalar-input invariant, not
an independently proved machine-code reachability result.

## Remaining release gates

- Inspect actual linked executables and **all** reachable Montgomery
  multiplication/reduction, point arithmetic, field inversion, scalar
  sampling, serialization and ML-KEM backend implementations across supported
  CPUs and compilers, including ARM64 and production compiler/LTO configurations.
- Verify the point-add exceptional-case reasoning and invalid input preconditions
  independently. Examine secret stack lifetime and allocator behavior.
- Run controlled dynamic constant-time testing and independent side-channel
  analysis. Source review, this disassembly spot check, functional tests and
  sanitizer success cannot establish absence of timing, cache, power or other
  side-channel leakage.
- Obtain external cryptographic security review before production deployment.
  This review does not extend any BoringSSL FIPS validation to the modified
  module.

No complete binary constant-time or production-security claim is made.
