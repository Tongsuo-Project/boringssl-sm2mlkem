// Differential-test adapter only. No production dependency on OpenSSL.
#include <openssl/bn.h>
#include <openssl/ec.h>
#include <openssl/obj_mac.h>
#include <array>
#include <cstdio>
#include <iostream>
#include <string>
#ifdef SM2_BORINGSSL
#include "crypto/fipsmodule/ec/internal.h"
#endif

static bool Encode(const EC_GROUP *g, const EC_POINT *p,
                   std::array<unsigned char, 65> &out) {
  return EC_POINT_point2oct(g, p, POINT_CONVERSION_UNCOMPRESSED,
                           out.data(), out.size(), nullptr) == out.size();
}
static void Hex(const unsigned char *p, size_t n) {
  for (size_t i = 0; i < n; ++i) std::printf("%02x", p[i]);
}
int main() {
#ifdef SM2_BORINGSSL
#ifdef SM2_BORINGSSL_LEGACY
  const EC_GROUP *g = EC_group_sm2();
#else
  const EC_GROUP *g = bssl::EC_group_sm2();
#endif
#else
  EC_GROUP *g = EC_GROUP_new_by_curve_name(NID_sm2);
#endif
  if (!g) return 1;
  BN_CTX *ctx = BN_CTX_new();
  BIGNUM *a = BN_new(), *b = BN_new();
  EC_POINT *pa = EC_POINT_new(g), *pb = EC_POINT_new(g),
           *peer = EC_POINT_new(g), *sa = EC_POINT_new(g), *sb = EC_POINT_new(g);
  if (!ctx || !a || !b || !pa || !pb || !peer || !sa || !sb) return 2;
  std::string ah, bh;
  while (std::cin >> ah >> bh) {
    std::array<unsigned char,65> ap{}, bp{}, as{}, bs{};
    if (!BN_hex2bn(&a, ah.c_str()) || !BN_hex2bn(&b, bh.c_str()) ||
        !EC_POINT_mul(g, pa, a, nullptr, nullptr, ctx) ||
        !EC_POINT_mul(g, pb, b, nullptr, nullptr, ctx) ||
        !Encode(g, pa, ap) || !Encode(g, pb, bp) ||
        !EC_POINT_oct2point(g, peer, bp.data(), bp.size(), ctx) ||
        !EC_POINT_mul(g, sa, nullptr, peer, a, ctx) ||
        !EC_POINT_oct2point(g, peer, ap.data(), ap.size(), ctx) ||
        !EC_POINT_mul(g, sb, nullptr, peer, b, ctx) ||
        !Encode(g, sa, as) || !Encode(g, sb, bs) || as != bs) return 3;
    Hex(ap.data(), ap.size()); std::printf(" ");
    Hex(bp.data(), bp.size()); std::printf(" ");
    Hex(as.data()+1, 32); std::printf("\n");
  }
  EC_POINT_free(pa); EC_POINT_free(pb); EC_POINT_free(peer);
  EC_POINT_free(sa); EC_POINT_free(sb); BN_clear_free(a); BN_clear_free(b);
  BN_CTX_free(ctx);
#ifndef SM2_BORINGSSL
  EC_GROUP_free(g);
#endif
  return 0;
}
