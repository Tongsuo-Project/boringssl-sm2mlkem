# Independent TLS 1.3 mTLS/cipher-suite matrix

The local TCP tests in this directory exercise distinct one-day RSA CA,
server and client credentials. The BoringSSL peer verifies the chain and
compares the leaf against the expected certificate, checks the client-side
server hostname, demands a client certificate when serving, and requires
a **fresh** TLS 1.3 handshake, group 4590 and the selected IETF cipher-suite
name. OpenSSL/Tongsuo use certificate verification with return-on-error and
a single TLS 1.3 cipher suite, and demand a client certificate when serving.
Both directions exchange an HTTP request and response.

Actual result: 12/12 successful handshakes.

| External implementation | BoringSSL role | AES-128-GCM | AES-256-GCM | ChaCha20-Poly1305 |
|---|---|---|---|---|
| OpenSSL 4.0.4 | Client | Pass | Pass | Pass |
| OpenSSL 4.0.4 | Server | Pass | Pass | Pass |
| Tongsuo 8.5.0 | Client | Pass | Pass | Pass |
| Tongsuo 8.5.0 | Server | Pass | Pass | Pass |

## Recorded environment and invocation

- Patched BoringSSL main: `990436f92f49f5817bcc062e472b269a02057c97`
- OpenSSL tag checkout: `17b1bb350226597ba99c8670164dc63576f0d715`
- Tongsuo tag checkout: `80cfbe3eb194a4d30da90742273c305ad4d096be`
- Local ephemeral certificate generator: OpenSSL 3.5.10
- Compiler: Debian GCC 14.2.0-19, x86-64

From the project workspace root, using already built libraries:

```sh
c++ -std=c++17 -O2 -Iwork/boringssl-main/include \
  boringssl-sm2mlkem/tests/interoperability/boringssl_mtls_peer.cc \
  work/build-main/libssl.a work/build-main/libcrypto.a -pthread \
  -o work/boringssl_mtls_peer
python3 boringssl-sm2mlkem/tests/interoperability/run_mtls.py \
  work/boringssl_mtls_peer \
  --peer work/openssl-404/apps/openssl \
  --peer work/tongsuo-850/apps/openssl \
  --logs boringssl-sm2mlkem/tests/interoperability/mtls-results \
  > boringssl-sm2mlkem/logs/main-mtls-suites.log 2>&1
```

For repeat runs, use a new, non-existing logs directory. The complete
command/results summary and individual endpoint logs are included. The
temporary CA/server/client private keys and certificates were removed on
exit. Some external CLI logs print session metadata for these closed,
ephemeral loopback test connections only; no live credentials are needed.

This matrix establishes positive mutual-authentication and suite
interoperability for RSA leaves, not a full authentication-negative-test
suite, mixed or ECDSA leaf chains, resumption, browser integration or QUIC.
