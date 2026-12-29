#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <cstring>
extern "C" int sm2_abi_probe(void* fn,uint64_t* out,const uint64_t* a,const uint64_t* b);
extern "C" void sm2_x86_64_mul_nohw(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_mul_adx(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_sqr_nohw(uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_sqr_adx(uint64_t*,const uint64_t*);
int main() {
  // Inputs use nontrivial long-carry values; direct ABI test does not make
  // its own claim about arithmetic correctness.
  alignas(64) uint64_t a[4]={0xffffffffffffffff,0xfffffffedfffffff,0xffffffffffffffff,0xfffffffdffffffff};
  alignas(64) uint64_t b[4]={0x765423219abcd012,0xffffffff00001000,0xffffffffffffffff,0x1234567809876543};
  alignas(64) uint64_t out[4]={};
  struct Fn {const char* name;void* f;bool adx;};
  Fn fns[]={
    {"mul_nohw",(void*)&sm2_x86_64_mul_nohw,false},
    {"sqr_nohw",(void*)&sm2_x86_64_sqr_nohw,false},
    {"mul_adx",(void*)&sm2_x86_64_mul_adx,true},
    {"sqr_adx",(void*)&sm2_x86_64_sqr_adx,true},
  };
  for (auto& f:fns) {
    if(f.adx && !(__builtin_cpu_supports("adx") && __builtin_cpu_supports("bmi2"))) {
      printf("SKIP %s unsupported CPU\n",f.name);continue;
    }
    int ok=sm2_abi_probe(f.f,out,a,b);
    printf("%s %s\n",f.name,ok?"PASS":"FAIL");
    if(!ok)return 1;
  }
}
