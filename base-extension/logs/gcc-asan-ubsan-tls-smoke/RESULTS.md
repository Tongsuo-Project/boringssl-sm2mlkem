# Preliminary TLS 1.3 full-handshake benchmark

**No network latency included. Not a production capacity estimate.**
Both endpoints are in one process connected by BIO pairs. The measured
interval starts after context, SSL, group policy, hostname, and BIO
setup, and ends when both client and server handshakes are complete.
It includes TLS framing, key exchange, ECDSA server authentication,
chain/hostname verification, and Finished processing, but not socket
creation, scheduling of a real network, DNS or application data.

TLS_AES_128_GCM_SHA256, fresh handshake only; session cache, ticket issue
and early data disabled. Ephemeral ECDSA P-256 CA/leaf is generated
by OpenSSL as test data; the benchmark links only the patched BoringSSL
static archives. Each sample asserts both peers' TLS version, selected
group, cipher suite, non-resumption, and successful verification.
A wrong-hostname negative check must fail certificate verification.
The normal scenario offers the single configured group's share; the
separate forced-HRR scenario is deliberately artificial (empty
initial key_share). Its RTT implications are not measured here.

The measurements are noisy due to concurrent VM builds/tasks. No
cycles, ARM64, network impairment, memory, 0-RTT, or production
verification or throughput numbers are claimed.

| Scenario | Group | Samples | Handshake p50 / p95 (µs) | HRR count | CH first / total bytes | SH final / total bytes |
|---|---|---:|---:|---:|---:|---:|
| initial-share | X25519MLKEM768 | 3 | 51018.1 / 141563.2 | 0 | 1376 / 1376 | 1210 / 1210 |
| initial-share | curveSM2MLKEM768 | 3 | 50976.8 / 52332.3 | 0 | 1409 / 1409 | 1243 / 1243 |
| initial-share | X25519 | 3 | 21465.0 / 27214.4 | 0 | 192 / 192 | 122 / 122 |
| initial-share | P-256 | 3 | 11211.9 / 15080.1 | 0 | 225 / 225 | 155 / 155 |
| forced-HRR | X25519MLKEM768 | 2 | 34416.8 / 36797.0 | 2 | 156 / 1532 | 1210 / 1298 |
| forced-HRR | curveSM2MLKEM768 | 2 | 43734.9 / 46976.7 | 2 | 156 / 1565 | 1243 / 1331 |
| forced-HRR | X25519 | 2 | 18798.8 / 19217.0 | 2 | 156 / 348 | 122 / 210 |
| forced-HRR | P-256 | 2 | 14759.4 / 15978.0 | 2 | 156 / 381 | 155 / 243 |

CH and SH lengths are actual complete TLS handshake messages,
including four-byte handshake headers, not TLS records or TCP packets.
In forced-HRR, totals include both messages. Plain SM2 is not
registered as a TLS group and so has no full TLS measurement.

Raw observations: [raw.csv](raw.csv).
CPU, compiler, cert-fixture commands, negative and concurrent smoke
test outcomes: [environment.txt](environment.txt).
