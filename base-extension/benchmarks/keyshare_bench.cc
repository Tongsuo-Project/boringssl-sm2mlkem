// Test-only microbenchmark. No private keys or shared secrets are recorded.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <openssl/bn.h>
#include <openssl/bytestring.h>
#include <openssl/ec.h>
#include <openssl/err.h>
#include <openssl/mem.h>
#include <openssl/ssl.h>
#include "crypto/bytestring/internal.h"
#include "crypto/fipsmodule/ec/internal.h"
#include "ssl/internal.h"

namespace {
using bssl::Array;
using bssl::MakeUnique;
using bssl::ScopedCBB;
using bssl::Span;
using bssl::SSLKeyShare;
using bssl::UniquePtr;
using Clock = std::chrono::steady_clock;

// Ordinary SM2 ECDHE comparator, not a TLS group registration. Use exactly
// the public scalar/point APIs and internal fixed group of the candidate.
class PlainSM2 final : public SSLKeyShare {
 public:
  uint16_t GroupID() const override { return 0; }

  bool Generate(CBB* out) override {
    priv_.reset(BN_new());
    UniquePtr<EC_POINT> point(EC_POINT_new(group_));
    return priv_ && point &&
           BN_rand_range_ex(priv_.get(), 1, EC_GROUP_get0_order(group_)) &&
           EC_POINT_mul(group_, point.get(), priv_.get(), nullptr, nullptr,
                        nullptr) &&
           EC_POINT_point2cbb(out, group_, point.get(),
                              POINT_CONVERSION_UNCOMPRESSED, nullptr);
  }

  bool Encap(CBB* out, Array<uint8_t>* secret, uint8_t* alert,
             Span<const uint8_t> peer) override {
    *alert = SSL_AD_INTERNAL_ERROR;
    return Generate(out) && Decap(secret, alert, peer);
  }

  bool Decap(Array<uint8_t>* secret, uint8_t* alert,
             Span<const uint8_t> peer) override {
    *alert = SSL_AD_INTERNAL_ERROR;
    UniquePtr<EC_POINT> point(EC_POINT_new(group_));
    UniquePtr<EC_POINT> result(EC_POINT_new(group_));
    UniquePtr<BIGNUM> x(BN_new());
    return priv_ && point && result && x && peer.size() == 65 &&
           peer[0] == POINT_CONVERSION_UNCOMPRESSED &&
           EC_POINT_oct2point(group_, point.get(), peer.data(), peer.size(),
                              nullptr) &&
           EC_POINT_mul(group_, result.get(), nullptr, point.get(), priv_.get(),
                        nullptr) &&
           EC_POINT_get_affine_coordinates_GFp(group_, result.get(), x.get(),
                                                nullptr, nullptr) &&
           secret->InitForOverwrite(32) &&
           BN_bn2bin_padded(secret->data(), 32, x.get());
  }

 private:
  const EC_GROUP* group_ = bssl::EC_group_sm2();
  UniquePtr<BIGNUM> priv_;
};

struct Group {
  const char* name;
  uint16_t id;
  size_t client_len;
  size_t server_len;
  size_t secret_len;
};

constexpr Group groups[] = {
    {"X25519", SSL_GROUP_X25519, 32, 32, 32},
    {"P-256", SSL_GROUP_SECP256R1, 65, 65, 32},
    {"SM2-plain-direct", 0, 65, 65, 32},
    {"X25519MLKEM768", SSL_GROUP_X25519_MLKEM768, 1216, 1120, 64},
    {"curveSM2MLKEM768", SSL_GROUP_CURVESM2_MLKEM768, 1249, 1153, 64},
};

UniquePtr<SSLKeyShare> Create(const Group& group) {
  if (group.id == 0) {
    return MakeUnique<PlainSM2>();
  }
  return SSLKeyShare::Create(group.id);
}

long long Nanos(Clock::time_point start, Clock::time_point end) {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(end - start)
      .count();
}

bool Sample(const Group& group, size_t sample, bool write) {
  uint8_t alert = SSL_AD_INTERNAL_ERROR;
  Array<uint8_t> client_share, server_share, server_secret, client_secret;
  ScopedCBB client_cbb, server_cbb;
  auto t0 = Clock::now();
  auto client = Create(group);
  if (!client || !CBB_init(client_cbb.get(), 32) ||
      !client->Generate(client_cbb.get()) ||
      !bssl::CBBFinishArray(client_cbb.get(), &client_share)) {
    return false;
  }
  auto t1 = Clock::now();
  auto server = Create(group);
  if (!server || !CBB_init(server_cbb.get(), 32) ||
      !server->Encap(server_cbb.get(), &server_secret, &alert, client_share) ||
      !bssl::CBBFinishArray(server_cbb.get(), &server_share)) {
    return false;
  }
  auto t2 = Clock::now();
  if (!client->Decap(&client_secret, &alert, server_share)) {
    return false;
  }
  auto t3 = Clock::now();
  // Untimed correctness guard. Record only public sizes and elapsed time.
  if (client_share.size() != group.client_len ||
      server_share.size() != group.server_len ||
      client_secret.size() != group.secret_len ||
      server_secret.size() != group.secret_len ||
      CRYPTO_memcmp(client_secret.data(), server_secret.data(),
                    group.secret_len) != 0) {
    std::fprintf(stderr, "share or secret check failed: %s\n", group.name);
    return false;
  }
  if (write) {
    std::printf("%zu,%s,%lld,%lld,%lld,%zu,%zu,%zu\n",
                sample, group.name, Nanos(t0,t1), Nanos(t1,t2), Nanos(t2,t3),
                client_share.size(), server_share.size(), client_secret.size());
  }
  return true;
}
}  // namespace

int main(int argc, char** argv) {
  size_t samples = 200;
  if (argc == 2) {
    char* end = nullptr;
    unsigned long initial = std::strtoul(argv[1], &end, 10);
    if (!end || *end || initial == 0 || initial > 100000) {
      return 2;
    }
    samples = initial;
  } else if (argc != 1) {
    return 2;
  }
  constexpr size_t num_groups = sizeof(groups) / sizeof(groups[0]);
  constexpr size_t warmup = 10;
  std::puts("sample,group,generate_ns,encap_ns,decap_ns,client_share_bytes,server_share_bytes,shared_secret_bytes");
  // Rotate order across rounds; warm the allocator and each path first.
  for (size_t i = 0; i < samples + warmup; i++) {
    for (size_t j = 0; j < num_groups; j++) {
      const Group& group = groups[(i + j) % num_groups];
      if (!Sample(group, i >= warmup ? i - warmup : 0, i >= warmup)) {
        std::fprintf(stderr, "benchmark failure: %s, round %zu\n", group.name, i);
        ERR_print_errors_fp(stderr);
        return 1;
      }
    }
  }
  return 0;
}
