# Chromium integration: draft TCP socket adapter, not browser release

Target: Chromium 159.0.8154.112. First patch the BoringSSL checkout pinned in its DEPS file with the matching two-phase BoringSSL series. The `chromium-159-browser` patch is generated against the four exact source files retrieved at that Chromium tag, and has not been compiled in a full Chromium checkout. It is deliberately separate from the library patch.

## Policy at new TLS socket creation

The draft adds disabled-by-default `net::features::kEnableSM2MLKEM` as a master gate. A trusted browser-vendor caller must populate `net::SSLConfig::sm2_mlkem_mode` per new connection:

- `kDisabled`: upstream configuration, cache and early-data behavior unchanged.
- `kCompatible`: with the feature enabled, add 4590 to existing supported groups or supply an explicit ordered group list containing 4590. Optional `sm2_mlkem_key_shares` is an ordered subset of the configured groups; the default sends 4590 and X25519 if present, in group-list order. This sends one large hybrid key share, not two. A peer that wants another configured group can issue HRR or select a compatible classical share. Compatible is **not a guarantee that 4590 is negotiated**.
- `kRequired`: the gate must be enabled or the socket fails; offer exactly 4590, enforce TLS 1.3, disable early data and session caching, and fail the completed handshake if group 4590 is absent or any session was reused. This deliberately requires a fresh full handshake; it does not claim PSK-only or PSK+DHE support for this policy.

The patch only affects the new TLS-over-TCP socket implementation. It does not set a product-wide network-service policy, wire enterprise configuration, or alter the BoringSSL certificate-verification policy. The final negotiated group check occurs before giving a new connection to application data. It is not sufficient by itself to enforce policy at the HTTP request layer.

## Mandatory product integration before enabling Required

1. Ensure the policy is chosen by trusted configuration before connection selection. Do not accept a server- or web-origin-controlled downgrade. Propagate it through the network service, relevant socket creation paths, HTTP/2 session and proxy/TLS-layer selection. Ensure Required never reuses an existing connection whose fresh exchange was not 4590; partition connection pools and HTTP/2 coalescing appropriately.
2. Do not permit Alt-Svc/HTTP/3/QUIC fallback for Required traffic in this phase. QUIC is deliberately excluded in the library. A Required TLS socket error must not trigger retry using an unprotected policy or an alternate transport.
3. Explicitly review proxy, CONNECT, HTTPS proxy, ECH fallback, certificate error and automatic retry handling. Preserve all existing authentication checks. Required should not bypass identity verification or become an exception to mixed-content policies.
4. Keep opt-in sessions and early data conservative until the vendor has verified the particular version's fresh key exchange semantics. Do not equate the negotiated-group field cached in a session with a fresh exchange.
5. Build full Chromium with matching BoringSSL and run net unit, browser and integration tests. Exercise Disabled versus unmodified upstream; Compatible with old and new peers; Required success, hard failure, pooled and coalesced connections, redirects, retries, 0-RTT and QUIC suppression. Verify actual 4590 and successful authenticated HTTPS application data against Tongsuo. Test policy rollback and process-level reconfiguration before releasing.

For other Chromium releases, port the small socket policy to the actual local release code. Do not try to apply the Chromium 159 patch to a different tag or infer equivalent policy from Supported Groups ordering alone.
