# Preliminary key-share microbenchmark

**Not a production acceptance benchmark.** This is a local,
single-process wall-clock microbenchmark, run while other project
builds/tasks may have been active. No CPU cycle measurements, ARM64,
TLS handshake/throughput, whole ClientHello/ServerHello, memory,
network impairments, or HRR statistics are claimed.

Each operation has 200 measured samples per group, after
ten complete rotating-order warmup rounds. Generate and Encap
include fresh object construction, CBB allocation, and share serialization;
Decap uses the generated client state. Destruction and a 32/64-byte
secret-equality check occur outside the timed intervals. SM2-plain-direct
uses standard EC APIs against the internal fixed SM2 group; the other four
rows use BoringSSL's TLS key-share factory. Times are in µs.

| Group | Generate p50 / p95 | Encap p50 / p95 | Decap p50 / p95 | Client / server share bytes |
|---|---:|---:|---:|---:|
| X25519 | 34.280 / 55.747 | 80.634 / 1389.187 | 48.650 / 91.511 | 32 / 32 |
| P-256 | 22.919 / 54.754 | 82.216 / 1923.133 | 64.567 / 1756.583 | 65 / 65 |
| SM2-plain-direct | 250.056 / 3997.322 | 566.679 / 5782.444 | 253.387 / 4150.285 | 65 / 65 |
| X25519MLKEM768 | 84.171 / 614.036 | 134.475 / 2509.715 | 93.826 / 1548.885 | 1216 / 1120 |
| curveSM2MLKEM768 | 306.879 / 2913.867 | 607.176 / 4586.280 | 300.971 / 2445.870 | 1249 / 1153 |

Raw samples: [raw.csv](raw.csv).
Build, CPU, compiler and command evidence: [environment.txt](environment.txt).

Share sizes exclude TLS framing, other extensions, certificate messages
and transport records. The 33-byte differential between the hybrids follows
their uncompressed SM2 vs X25519 share encodings; it is not a measurement
of the entire ClientHello or ServerHello.
