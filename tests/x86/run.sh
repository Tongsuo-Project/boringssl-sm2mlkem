#!/usr/bin/env bash
# Execute from Linux x86-64. Native ADX variant requires ADX and BMI2 CPU support.
set -euxo pipefail
E="$(realpath "$(dirname "$0")")"
S="$(realpath "$1")"
perl "$S/crypto/fipsmodule/ec/asm/sm2-x86_64-asm.pl" elf "$E/sm2-linux.S"
perl "$S/crypto/fipsmodule/ec/asm/sm2-x86_64-asm.pl" macosx "$E/sm2-apple.S"
perl "$S/crypto/fipsmodule/ec/asm/sm2-x86_64-asm.pl" nasm "$E/sm2-win.asm"
cc -c -I"$S/include" -o "$E/sm2.o" "$E/sm2-linux.S"
cc -shared -fPIC "$E/wrap.c" "$E/sm2.o" -o "$E/sm2-test.so"
for n in diff addsub-diff double-diff pointadd-diff double-n-diff; do
  python3 "$E/$n.py"
done
