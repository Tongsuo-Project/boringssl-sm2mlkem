#!/usr/bin/env bash
# Future CI recipe; requires supported Clang/Clang++ and Go.
set -euo pipefail
src=$(realpath "${1:?patched BoringSSL checkout required}")
root=$(realpath -m "${2:?directory for sanitizer builds required}")
jobs=${JOBS:-4}
command -v clang >/dev/null; command -v clang++ >/dev/null; command -v go >/dev/null
mkdir -p "$root"
for mode in asan ubsan tsan; do
  build="$root/$mode"
  opt=${mode^^}
  CC=clang CXX=clang++ cmake -S "$src" -B "$build" -GNinja \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo -D"$opt"=1 -DBUILD_TESTING=ON
  cmake --build "$build" --target crypto_test ssl_test bssl_shim -j "$jobs"
  (cd "$src"; "$build/crypto_test" --gtest_filter='ECTest.SM2*')
  (cd "$src"; "$build/ssl_test" --gtest_filter='SSLTest.SM2MLKEM768*')
  (cd "$src/ssl/test/runner"; go test -count=1 \
    -shim-path "$build/ssl/test/bssl_shim" -test 'SM2MLKEM768*')
done
