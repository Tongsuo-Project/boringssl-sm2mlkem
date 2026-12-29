#!/usr/bin/env bash
# Test-only: validate an existing native SM2 BoringSSL port/archive.
# Usage:
#   CXX=g++ ./validate_native_port.sh SRC BUILD OPENSSL_REFERENCE OUT
#     [--legacy] [--qemu /path/to/qemu-aarch64]
#
# SRC and BUILD are the actual source and CMake directories, with
# BUILD/libcrypto.a and BUILD/libssl.a. OPENSSL_REFERENCE must be an
# independently OpenSSL-linked executable of ../sm2_ecdh.cc.
# For ARM64 cross-validation, set CXX to a host wrapper that invokes the
# ARM64 Linux C++ compiler and pass --qemu; static Linux executables are
# linked so no target dynamic loader is required. QEMU timings are not
# native benchmark results. Use CXX_FLAGS for toolchain-specific options.
set -euo pipefail
die() { printf '%s\n' "$*" >&2; exit 2; }
[ "$#" -ge 4 ] || die "Usage: $0 SRC BUILD OPENSSL_REFERENCE OUT [--legacy] [--qemu /path/to/qemu-aarch64]"
src="$(realpath "$1")"
build="$(realpath "$2")"
oracle="$(realpath "$3")"
mkdir -p "$4"
out="$(realpath "$4")"
shift 4
legacy=()
qemu=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --legacy) legacy=(-DSM2_BORINGSSL_LEGACY); shift ;;
    --qemu) [ "$#" -ge 2 ] || die "--qemu requires an executable"; qemu="$(realpath "$2")"; shift 2 ;;
    *) die "Unknown option: $1" ;;
  esac
done
tests="$(cd "$(dirname "$0")" && pwd)"
cxx="${CXX:-c++}"
read -r -a extra_flags <<< "${CXX_FLAGS:-}"
link_flags=()
[ -z "$qemu" ] || link_flags=(-static)
lib="$build/libcrypto.a"
[ -f "$lib" ] || die "No $lib"
[ -x "$oracle" ] || die "Reference executable is not executable"
[ -z "$qemu" ] || [ -x "$qemu" ] || die "QEMU executable is not executable"
adapter="$tests/native_review_runner.cc"
if [ "${#legacy[@]}" -ne 0 ]; then
  adapter="$tests/native_review_runner_131.cc"
fi
# Execute the exact newly built test binary, either directly or through
# a thin test wrapper. The wrapper contains paths only, no test logic.
runner_path() {
  local bin="$1"
  if [ -z "$qemu" ]; then
    printf '%s\n' "$bin"
  else
    local wrapper="$bin.sh"
    printf '#!/bin/bash\nexec %q %q "$@"\n' "$qemu" "$bin" > "$wrapper"
    chmod +x "$wrapper"
    printf '%s\n' "$wrapper"
  fi
}
export LC_ALL=C
{
  git -C "$src" rev-parse HEAD HEAD^{tree}
  "$cxx" --version | sed -n '1,4p'
  sha256sum "$lib"
  [ ! -f "$build/libssl.a" ] || sha256sum "$build/libssl.a"
  sha256sum "$oracle"
  [ -z "$qemu" ] || "$qemu" --version | sed -n '1p'
} > "$out/environment.log"
set -x
"$cxx" -std=gnu++17 -O2 -DNDEBUG -Wno-deprecated-declarations "${extra_flags[@]}" "${link_flags[@]}" -DSM2_BORINGSSL "${legacy[@]}" -I"$src/include" -I"$src" "$tests/../sm2_ecdh.cc" "$lib" -pthread -ldl -o "$out/sm2-diff"
python3 "$tests/../run.py" "$(runner_path "$out/sm2-diff")" "$oracle" | tee "$out/ecdh.log"
"$cxx" -std=gnu++17 -O2 -DNDEBUG "${extra_flags[@]}" "${link_flags[@]}" -I"$src/include" -I"$src" "$adapter" "$lib" -pthread -ldl -o "$out/native-runner"
python3 "$tests/native_review.py" "$(runner_path "$out/native-runner")" --random-field 1000 --random-point 10 --save "$out/native.log"
python3 "$tests/signed_window_review.py" "$(runner_path "$out/native-runner")" | tee "$out/signed-window.log"
"$cxx" -std=gnu++17 -O2 -DNDEBUG "${extra_flags[@]}" "${link_flags[@]}" -I"$src/include" -I"$src" "$tests/affine_review_runner.cc" "$lib" -pthread -ldl -o "$out/affine-runner"
python3 "$tests/affine_review.py" "$(runner_path "$out/affine-runner")" | tee "$out/affine.log"
if [ -n "$qemu" ]; then
  # Extract the actually built AArch64 object. Do not assemble a substitute.
  object="$(ar t "$lib" | grep 'sm2-armv8.*linux.*\.o$')"
  [ "$(printf '%s\n' "$object" | wc -l)" -eq 1 ] || die "Unexpected SM2 native arm object count"
  ar p "$lib" "$object" > "$out/sm2-arm.o"
  sha256sum "$out/sm2-arm.o" > "$out/native-object.log"
  "$cxx" -std=gnu++20 -O2 "${extra_flags[@]}" "${link_flags[@]}" "$tests/abi_test_arm_native.cc" "$tests/abi_aarch64.S" "$out/sm2-arm.o" -o "$out/abi"
  "$(runner_path "$out/abi")" | tee "$out/abi.log"
  "$cxx" -std=gnu++17 -O2 "${extra_flags[@]}" "${link_flags[@]}" "$tests/raw_add_review_runner.cc" "$tests/abi_aarch64.S" "$out/sm2-arm.o" -o "$out/raw-add"
  SM2_RAW_RANDOM="${SM2_RAW_RANDOM:-500}" python3 "$tests/raw_add_review.py" "$(runner_path "$out/raw-add")" | tee "$out/raw-add.log"
fi
