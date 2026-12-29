// Test-only direct AAPCS64 probe. Run on native Linux ARM64 alongside
// abi_aarch64.S and the generated native SM2 assembly object.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
extern "C" int sm2_abi_probe(void*,uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_arm64_mul(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_arm64_sqr(uint64_t*,const uint64_t*);
extern "C" void sm2_arm64_add(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_arm64_sub(uint64_t*,const uint64_t*,const uint64_t*);
extern "C" void sm2_arm64_point_double(uint64_t*,const uint64_t*);
struct alignas(64) Buf {
  uint64_t before=UINT64_C(0xbead18ab20936ca2), w[12]={}, after=UINT64_C(0x9331df00322073a5);
  bool ok() const { return before==UINT64_C(0xbead18ab20936ca2)&&after==UINT64_C(0x9331df00322073a5); }
};
int main() {
  const Buf p0={.w={0xffffffffffffffff,0xfffffffedfffffff,0xffffffffffffffff,0xfffffffdffffffff,
                   0x765423219abcd012,0xffffffff00001000,0xffffffffffffffff,0x1234567809876543,
                   1,0,0,0}};
  const Buf p1={};
  struct Fn {const char* name;void* f;};
  Fn fns[]={
    {"mul",(void*)&sm2_arm64_mul},
    {"sqr",(void*)&sm2_arm64_sqr},
    {"add",(void*)&sm2_arm64_add},
    {"sub",(void*)&sm2_arm64_sub},
    {"point_double",(void*)&sm2_arm64_point_double},
  };
  for(const auto& f:fns){
    for(const auto* p:{&p0,&p1})for(unsigned alias=0;alias<3;++alias){
      Buf a=*p,b=p0,out;
      uint64_t* r=alias==1?a.w:alias==2?b.w:out.w;
      bool ok=sm2_abi_probe(f.f,r,a.w,b.w)&&a.ok()&&b.ok()&&out.ok()
        &&(alias==1||memcmp(a.w,p->w,sizeof(a.w))==0)
        &&(alias==2||memcmp(b.w,p0.w,sizeof(b.w))==0);
      if(!ok){printf("FAIL %s alias %u\n",f.name,alias);return 1;}
    }
    printf("PASS %s out/a/b alias, nontrivial/zero inputs\n",f.name);
  }
}
