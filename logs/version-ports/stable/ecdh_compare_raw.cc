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
int main(int argc, char **argv) {
  bool reverse = argc == 2 && atoi(argv[1]) != 0;
  printf("curve,operation,sample,ns\n");
  for(int order=0;order<2;order++){
    int sm2=order^reverse;
#ifdef BSSL
    const EC_GROUP *g=sm2?bssl::EC_group_sm2():EC_group_p256();
#else
    EC_GROUP *g=EC_GROUP_new_by_curve_name(sm2?NID_sm2:NID_X9_62_prime256v1);
#endif
    if(!g)return 2;
    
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
      if (i >= 0) {
        auto ns = [](Clock::duration d) { return std::chrono::duration_cast<std::chrono::nanoseconds>(d).count(); };
        const char *label = sm2 ? "SM2" : "P-256";
        printf("%s,generate,%d,%lld\n", label, 2*i, (long long)ns(t1-t0));
        printf("%s,generate,%d,%lld\n", label, 2*i+1, (long long)ns(t2-t1));
        printf("%s,derive,%d,%lld\n", label, 2*i, (long long)ns(t3-t2));
        printf("%s,derive,%d,%lld\n", label, 2*i+1, (long long)ns(t4-t3));
      }
      EC_KEY_free(a);EC_KEY_free(b);
    }

#ifndef BSSL
    EC_GROUP_free(g);
#endif
  }
}
