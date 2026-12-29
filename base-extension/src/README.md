# Canonical implementation and version adapters

The canonical source change is the two ordered commits in `patches/boringssl-main`. The generated constants script and header live inside Phase 1, next to the upstream EC implementation; they are identical across the full TLS adapters. Phase 2 composes the existing EC and ML-KEM functions rather than implementing a second algorithm.

Each pinned release has its own generated patch series. The differences are version adaptation (C versus C++ EC files and linkage, array initialization API, NID numbers generated with that release's generator, TLS group vectors/transport checks, handoff APIs, and Go runner structure). The patch application utility intentionally does not transform, guess, or fuzz-match a BoringSSL revision at installation time. Future versions should be ported from the canonical source and independently reviewed/tested. See BASELINE.md and manifest.json.
