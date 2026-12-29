// Test-only direct ABI probes; link the compiler-generated assembly object
// separately from production BoringSSL. Independently checks SysV AMD64.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
extern "C" int sm2_abi_probe(void*,uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_mul_nohw(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_mul_adx(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_sqr_nohw(uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_sqr_adx(uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_add(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_sub(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_point_double_nohw(uint64_t*,const uint64_t*);
extern "C" void sm2_x86_64_point_double_adx(uint64_t*,const uint64_t*);
struct alignas(64) Buf {
  uint64_t before=UINT64_C(0xbead18ab20936ca2), w[12]={}, after=UINT64_C(0x9331df00322073a5);
  bool ok() const { return before==UINT64_C(0xbead18ab20936ca2)&&after==UINT64_C(0x9331df00322073a5); }
};
int main() {
  // Direct ABI check uses nontrivial canonical field coordinates and the point
  // at infinity; arithmetic accuracy checked by native_review.py separately.
  const Buf p0={.w={0xffffffffffffffff,0xfffffffedfffffff,0xffffffffffffffff,0xfffffffdffffffff,
                   0x765423219abcd012,0xffffffff00001000,0xffffffffffffffff,0x1234567809876543,
                   1, 0, 0, 0}};
  const Buf p1={};
  struct Fn {const char* name; void* f; bool adx; bool point;};
  Fn fns[]={
    {"mul_nohw",(void*)&sm2_x86_64_mul_nohw,false,false},
    {"sqr_nohw",(void*)&sm2_x86_64_sqr_nohw,false,false},
    {"mul_adx",(void*)&sm2_x86_64_mul_adx,true,false},
    {"sqr_adx",(void*)&sm2_x86_64_sqr_adx,true,false},
    {"add",(void*)&sm2_x86_64_add,false,false},
    {"sub",(void*)&sm2_x86_64_sub,false,false},
    {"point_double_nohw",(void*)&sm2_x86_64_point_double_nohw,false,true},
    {"point_double_adx",(void*)&sm2_x86_64_point_double_adx,true,true},
  };
  for (const auto& f:fns) {
    if(f.adx && !(__builtin_cpu_supports("adx") && __builtin_cpu_supports("bmi2"))) {
      printf("SKIP %s unsupported CPU\n",f.name);continue;
    }
    for (const auto* p:{&p0,&p1}) for(unsigned alias=0;alias<3;++alias) {
      Buf a=*p,b=p0,out;
      uint64_t* r=alias==1?a.w:alias==2?b.w:out.w;
      bool ok=sm2_abi_probe(f.f,r,a.w,b.w) && a.ok() && b.ok() && out.ok()
        && (alias==1 || memcmp(a.w,p->w,sizeof(a.w))==0)
        && (alias==2 || memcmp(b.w,p0.w,sizeof(b.w))==0);
      if(!ok){printf("FAIL %s alias %u\n",f.name,alias);return 1;}
    }
    printf("PASS %s out/a/b alias, nontrivial/zero inputs\n",f.name);
  }
}
