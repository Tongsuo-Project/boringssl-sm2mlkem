#include <openssl/ec.h>
#include <openssl/ecdh.h>
#include <openssl/obj_mac.h>
#include <openssl/crypto.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
#ifdef BSSL
#include "crypto/fipsmodule/ec/internal.h"
#endif

using Clock=std::chrono::steady_clock;
static double us(Clock::duration d) { return std::chrono::duration<double,std::micro>(d).count(); }
int main() {
  for(int sm2=0;sm2<2;sm2++){
#ifdef BSSL
    const EC_GROUP *g=sm2?bssl::EC_group_sm2():EC_group_p256();
#else
    EC_GROUP *g=EC_GROUP_new_by_curve_name(sm2?NID_sm2:NID_X9_62_prime256v1);
#endif
    if(!g)return 2;
    std::vector<double> gen,derive;
    for(int i=-20;i<250;i++){
      EC_KEY *a=EC_KEY_new(), *b=EC_KEY_new();
      if(!a||!b||!EC_KEY_set_group(a,g)||!EC_KEY_set_group(b,g))return 3;
      auto t0=Clock::now();
      if(!EC_KEY_generate_key(a))return 4;
      auto t1=Clock::now();
      if(!EC_KEY_generate_key(b))return 5;
      auto t2=Clock::now();
      unsigned char x[32],y[32];
      if(ECDH_compute_key(x,32,EC_KEY_get0_public_key(b),a,nullptr)!=32)return 6;
      auto t3=Clock::now();
      if(ECDH_compute_key(y,32,EC_KEY_get0_public_key(a),b,nullptr)!=32||CRYPTO_memcmp(x,y,32))return 7;
      auto t4=Clock::now();
      if(i>=0){gen.push_back(us(t1-t0));gen.push_back(us(t2-t1));derive.push_back(us(t3-t2));derive.push_back(us(t4-t3));}
      EC_KEY_free(a);EC_KEY_free(b);
    }
    std::sort(gen.begin(),gen.end());std::sort(derive.begin(),derive.end());
    printf("%s median generate %.2f us, derive %.2f us; 250 pairs match\n",sm2?"SM2":"P-256",gen[gen.size()/2],derive[derive.size()/2]);
#ifndef BSSL
    EC_GROUP_free(g);
#endif
  }
}
