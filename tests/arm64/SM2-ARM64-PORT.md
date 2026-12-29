# AArch64 SM2 Montgomery assembly port

The assembly kernels use the RFC 8998/SM2 field prime
`0xfffffffeffffffffffffffffffffffffffffffff00000000ffffffffffffffff`.
They are **not** extensions of the P-256 modulus-specific field assembly.

## Upstream origin

* GMSM v0.45.6, commit `e7b8b123adf837a441c489f4fdee66c7443c2188`,
  `internal/sm2ec/p256_asm_arm64.s`. SHA-256:
  `b05ccf25a09ed6de2996814e55e64aa771a8bc9b6fe1b0f7ccc5bf7e8309c8ac`.
  Multiplication, squaring and the internal subtraction schedule used by
  point doubling and addition are from that source, as are point doubling,
  raw Jacobian add and the raw Jacobian-affine add arithmetic core. The
  formulas and arithmetic instruction schedules remain the same. The
  original mixed-add sign/zero/selection wrapper is used neither by this
  raw kernel nor by the C ABI. GMSM's source is MIT licensed.
* OpenSSL 4.0.4, `crypto/ec/asm/ecp_sm2p256-armv8.pl`. SHA-256:
  `c54895863416435bf94a887a3b812c3778b1173ee0c192d62e9b7ff59b5f8f88`.
  Only `bn_mod_add` and `bn_mod_sub` linear field routines are adapted.
  OpenSSL's SM2 multiplication/squaring routines are ordinary-residue
  operations and are **not** suitable for this Montgomery representation.
  OpenSSL source is Apache-2.0 licensed.
* GMSM field and point arithmetic use a four-word, little-endian limb
  representation and the same SM2 prime as the generic BoringSSL path.
  The generator changes assembler syntax, native ABI entry/exit, scratch
  placement, and secret-temporary cleansing. It pins both input hashes.
* The generated Perl source and generated `.S` files carry the relevant
  original licensing notices. No runtime external dependencies.

## Interfaces

All field elements are canonical residues in Montgomery form, with four
64-bit little-endian limbs. Inputs are read before output writes; aliasing
of output and input is supported.

```c
void sm2_arm64_mul(uint64_t out[4], const uint64_t a[4],
                   const uint64_t b[4]);
void sm2_arm64_sqr(uint64_t out[4], const uint64_t a[4]);
void sm2_arm64_add(uint64_t out[4], const uint64_t a[4],
                   const uint64_t b[4]);
void sm2_arm64_sub(uint64_t out[4], const uint64_t a[4],
                   const uint64_t b[4]);
void sm2_arm64_point_double(uint64_t out[12], const uint64_t in[12]);
uint64_t sm2_arm64_point_add_raw(uint64_t out[12], const uint64_t a[12],
                                const uint64_t b[12]);
void sm2_arm64_point_add_affine_raw(uint64_t out[12], const uint64_t a[12],
                                   const uint64_t b[8]);
```

Point operations use a compact Jacobian XYZ layout, each field element
four limbs. It must **not** receive a pointer to a BoringSSL
`EC_JACOBIAN` unless that layout has been explicitly verified; the C
dispatch should pack/unpack the coordinates. Infinity is represented by
Z=0. Noncanonical inputs and non-SM2 scalars/fields are not in the
function contract.

The kernels have no operand-dependent jumps, data-dependent memory
addresses or table lookups, and use the established BoringSSL AARCH64
BTI and pointer authentication entry/exit macros. Platform register
x18 is not touched. Callee-save registers used are restored. The
point kernels' field scratch values (128, 384 and 256 bytes respectively)
are explicitly cleared before frame release. This is a code review property,
not a demonstration of side-channel security on arbitrary hardware.

Both raw add kernels are **incomplete** distinct finite-point formulas,
including opposite points, which return infinity as Z=0. The caller
must separately perform masked selection for infinity and zero-table
entries. `sm2_arm64_point_add_raw` returns 1 if cross-multiplied X and Y
coordinates match, else 0. On any secret-dependent equality path the
caller must compute double unconditionally and select it with a mask.
The equality flag is meaningful for finite inputs only. The raw mixed
kernel does not return an equality flag, and is correct only where
finite equality has been proven impossible. These are internal kernels
and must not be used directly as a general complete point-add API.
P-256-specific unequal-point invariants and signed-window recoding
proofs cannot be assumed for the distinct SM2 group order; those are
responsibilities of the dispatch and scalar multiplication layers.

## Regenerating and validating

From the BoringSSL checkout:

```sh
python crypto/fipsmodule/ec/asm/gen_sm2_arm64_perlasm.py \
  /path/to/gmsm/internal/sm2ec/p256_asm_arm64.s \
  /path/to/openssl/crypto/ec/asm/ecp_sm2p256-armv8.pl \
  crypto/fipsmodule/ec/asm/sm2-armv8-asm.pl
for flavour in linux64 ios64 win64; do
  perl crypto/fipsmodule/ec/asm/sm2-armv8-asm.pl "$flavour" "/tmp/sm2-$flavour.S"
done
zig cc -target aarch64-linux-gnu -nostdlib -static -Iinclude \
  /tmp/sm2-linux64.S -Wl,-e,sm2_arm64_mul -o /tmp/sm2-arm64.elf
zig cc -target aarch64-macos -Iinclude -c /tmp/sm2-ios64.S -o /tmp/sm2-macho.o
zig cc -target aarch64-windows-msvc -Iinclude -c /tmp/sm2-win64.S -o /tmp/sm2-coff.obj
python crypto/fipsmodule/ec/asm/sm2_arm64_field_emu.py /tmp/sm2-arm64.elf --random 10000
python crypto/fipsmodule/ec/asm/sm2_arm64_point_emu.py /tmp/sm2-arm64.elf --random 10000
python crypto/fipsmodule/ec/asm/sm2_arm64_point_emu.py /tmp/sm2-arm64.elf --random 10000 --add-only
python crypto/fipsmodule/ec/asm/sm2_arm64_point_emu.py /tmp/sm2-arm64.elf --random 10000 --mixed-only
```

The emulator scripts require Unicorn and pyelftools. Tests execute
actual assembled AArch64 instructions and compare the results against
independent Python big-integer arithmetic. They test in-place aliases,
canonical outputs, output canaries, stack scratch cleansing (point
kernels), and AAPCS64 callee-saves. Point tests
add affine normalization, infinity representatives, varying projective
Z coordinates and a sample of equal instruction/memory address traces.
Raw Jacobian add tests verify the equality indicator against an
independent cross-product oracle and exercise positive, opposite, equal,
and infinity operands. The test harness models the required wrapper
selection separately; this does not validate production C glue. Raw mixed
tests use distinct finite and opposite points with affine second
coordinates, and also cover aliases and trace equality.

These tests do **not** measure native ARM64 timing, establish full constant
time on physical hardware, exercise the full TLS codepath, or test
native OS loader/unwind behavior. Native ARM64 benchmarks and integrated
sanitizer/regression testing remain separate acceptance requirements.
