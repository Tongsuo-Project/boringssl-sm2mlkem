// Direct raw incomplete point-add differential. Test-only, native assembly ABI.
#include <cstdint>
#include <cstring>
#include <string>
#include <iostream>
using word=uint64_t;
#if defined(__x86_64__)
extern "C" word sm2_x86_64_point_add_nohw(word*,const word*,const word*);
extern "C" word sm2_x86_64_point_add_adx(word*,const word*,const word*);
extern "C" word sm2_x86_64_point_add_affine_nohw(word*,const word*,const word*);
extern "C" word sm2_x86_64_point_add_affine_adx(word*,const word*,const word*);
#elif defined(__aarch64__)
extern "C" word sm2_arm64_point_add_raw(word*,const word*,const word*);
extern "C" void sm2_arm64_point_add_affine_raw(word*,const word*,const word*);
#else
#error Native arch required
#endif
extern "C" int sm2_abi_probe(void*,word*,const word*,const word*);
struct alignas(64) Guard {
  uint64_t before=0x1122334455667788ull, v[12]={}, after=0xaaaabbbbccccddddull;
  bool ok() const {return before==0x1122334455667788ull&&after==0xaaaabbbbccccddddull;}
};
bool read(word* dst,unsigned n) {
  for(unsigned j=0;j<n;++j) {
    std::string h;
    if(!(std::cin>>h)||h.size()!=64)return false;
    for(unsigned i=0;i<4;++i)dst[4*j+i]=0;
    for(unsigned i=0;i<64;++i){
      char c=h[63-i];if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;
      unsigned d=c<='9'?c-'0':c-'a'+10;
      dst[4*j+i/16]|=word(d)<<(4*(i%16));
    }
  }
  return true;
}
std::string hex(const word* a) {
  std::string s(64,'0');static const char d[]="0123456789abcdef";
  for(unsigned i=0;i<64;++i)s[63-i]=d[(a[i/16]>>(4*(i%16)))&15];
  return s;
}
int main(int argc,char**) {
  // x86 default tests integer-only path; pass one arg to request ADX/BMI2,
  // never force-enable a CPU feature. ARM64 always uses base integer ISA.
  bool adx=argc>1;
#if defined(__x86_64__)
  if(adx && !(__builtin_cpu_supports("adx")&&__builtin_cpu_supports("bmi2")))return 77;
#else
  (void)adx;
#endif
  unsigned mixed,alias;
  while(std::cin>>mixed>>alias){
    Guard a,b,out;
    if(mixed>1||alias>2||!read(a.v,3)||!read(b.v,mixed?2:3))return 1;
    const auto orig_a=a,orig_b=b;
    word* r=alias==1?a.v:alias==2?b.v:out.v;
    word eq=2;  // 2 = mixed ARM path has no public equality result
    void* f=nullptr;
#if defined(__x86_64__)
    auto fn=mixed?(adx?sm2_x86_64_point_add_affine_adx:sm2_x86_64_point_add_affine_nohw):
                  (adx?sm2_x86_64_point_add_adx:sm2_x86_64_point_add_nohw);
    f=(void*)fn;
    eq=fn(r,a.v,b.v);
#else
    if(mixed){f=(void*)&sm2_arm64_point_add_affine_raw;sm2_arm64_point_add_affine_raw(r,a.v,b.v);}
    else {f=(void*)&sm2_arm64_point_add_raw;eq=sm2_arm64_point_add_raw(r,a.v,b.v);}
#endif
    if(!a.ok()||!b.ok()||!out.ok()||
       (alias!=1&&memcmp(a.v,orig_a.v,sizeof(a.v)))||
       (alias!=2&&memcmp(b.v,orig_b.v,sizeof(b.v))))return 2;
    std::cout<<eq<<" "<<hex(r)<<" "<<hex(r+4)<<" "<<hex(r+8)<<"\n";
    // Independent ABI probe using original input copies, same alias mode.
    a=orig_a;b=orig_b;out=Guard{};
    if(!sm2_abi_probe(f,r,a.v,b.v)||!a.ok()||!b.ok()||!out.ok()||
       (alias!=1&&memcmp(a.v,orig_a.v,sizeof(a.v)))||
       (alias!=2&&memcmp(b.v,orig_b.v,sizeof(b.v))))return 3;
  }
}
