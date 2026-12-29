// Test-only local parser/KEM fuzz target; no network interaction.
#include <openssl/bytestring.h>
#include <openssl/err.h>
#include <openssl/ssl.h>
#include "ssl/internal.h"
#include <cstdlib>
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size == 0 || size > 4096) return 0;
  const bool decap = (data[0] & 1) != 0;
  auto share = bssl::SSLKeyShare::Create(4590);
  if (!share) std::abort();
  bssl::ScopedCBB out;
  bssl::Array<uint8_t> secret;
  uint8_t alert = SSL_AD_INTERNAL_ERROR;
  if (!CBB_init(out.get(), 0)) return 0;
  bssl::Span<const uint8_t> peer(data + 1, size - 1);
  bool ok;
  if (decap) {
    if (!share->Generate(out.get())) return 0;
    ok = share->Decap(&secret, &alert, peer);
    // Same-length invalid KEM ciphertext may yield a replacement secret.
    if (ok && (peer.size() != 1153 || secret.size() != 64)) std::abort();
  } else {
    ok = share->Encap(out.get(), &secret, &alert, peer);
    if (ok && (peer.size() != 1249 || CBB_len(out.get()) != 1153 || secret.size() != 64)) std::abort();
  }
  ERR_clear_error();
  return 0;
}
