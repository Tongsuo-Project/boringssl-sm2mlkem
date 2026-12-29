# Focused local KeyShare fuzzing (not yet executed)

The patch registers 4590 in the existing upstream TLS fuzz harness. The additional `sm2mlkem_keyshare_fuzzer.cc` directly exercises 4590 Encap/Decap and the existing SM2 point parser in a local process. It limits input size, checks successful output lengths, and deliberately does not treat same-length ML-KEM implicit rejection as a parse failure.

Use a supported Clang and its libFuzzer on the matching pinned, patched main tree. To retain normal input validation rather than enable BoringSSL's special unsafe fuzz mode, build with ASan and coverage instrumentation, and link the test-only target:

```sh
CC=clang CXX=clang++ cmake -S "$BSSL" -B "$BUILD" -GNinja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo -DASAN=1 \
  -DCMAKE_C_FLAGS=-fsanitize=fuzzer-no-link \
  -DCMAKE_CXX_FLAGS=-fsanitize=fuzzer-no-link
cmake --build "$BUILD" --target ssl crypto -j4
clang++ -std=c++17 -O1 -g -fsanitize=fuzzer,address \
  -I"$BSSL/include" -I"$BSSL" tests/fuzz/sm2mlkem_keyshare_fuzzer.cc \
  "$BUILD/libssl.a" "$BUILD/libcrypto.a" -pthread -o "$BUILD/sm2mlkem_fuzz"
mkdir -p "$BUILD/corpus"
"$BUILD/sm2mlkem_fuzz" "$BUILD/corpus" -max_len=1250 -max_total_time=600
```

Add valid client and server share seeds from the matching test adapter and preserve original corpora. Record compiler, flags, hashes, duration, execution count and outcomes. Run upstream normal-mode TLS fuzz tests in addition. Never deploy a fuzzing build. This target passed syntax compilation and a separate 402-input deterministic smoke driver, both normal Release and GCC ASan+UBSan (address/UB-only rerun; LSan unavailable). Clang instrumentation and a substantive coverage-guided fuzz run have not been executed here. Commands are provided as a next-stage CI recipe, not as successful execution evidence.
