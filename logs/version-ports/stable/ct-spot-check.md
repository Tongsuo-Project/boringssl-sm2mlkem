# Limited Stable x86-64 fixed-base machine-code spot check

Release GCC 14.2.0 machine code object for `bssl::ec_GFp_sm2_mul_base`; see fixedbase-disasm.txt, extracted using:

```
objdump -drwC --disassemble='bssl::ec_GFp_sm2_mul_base(ec_group_st const*, bssl::EC_JACOBIAN*, bssl::EC_SCALAR const*)' "$B/CMakeFiles/fipsmodule.dir/crypto/fipsmodule/bcm.cc.o"
```

Manual inspection of conditional jump sites in the emitted function found:

- 0x105a6: tested AVX2 capability returned by public CPU capability getter (bit mask 0x20).
- 0x10951 and 0x10e82: public fixed-window loop progression, bit offset compared with 0x103. Offset starts at 7 and advances by 7 per iteration.
- 0x10979/0x10982 and 0x10eaa/0x10eb3: public scalar limb extraction offset and offset+width boundary checks. Scalar loads use indexes derived from public offsets, not secret digits.
- 0x10aca and 0x1100a: public BMI2/ADX capability mask compare (0x80100, at 0x10a5b and 0x10f96); intervening moves and SSE ops retain flags. Calls use either the baseline or ADX point-add implementation.
- Remaining jumps are unconditional. Secret digit magnitude and sign are formed by bit arithmetic, masked selection and public fixed-scan W7 selector calls; no observed conditional jump on the sign/digit or point-at-infinity masks at this site.

This is a limited manual code-generation spot check of one wrapper. It is not a CT proof, automated branch/address taint analysis, cache/timing statistical certification, or binary review of every field/point/caller/fallback path. Exact native assembly text, constants, unwind data, and relocation parity to the already-reviewed main candidate appear in parity-main.log. OS/compiler-specific code generation needs independent review. The previously reviewed P-256 W7/W5 selector reuse is modulus-agnostic selection only; all inputs and point arithmetic here are SM2-specific.
