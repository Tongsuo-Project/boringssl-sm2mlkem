// Independent test driver for the production group affine conversion path.
#include <array>
#include <cstring>
#include <iostream>
#include <string>
#include <openssl/err.h>
#include "crypto/fipsmodule/ec/internal.h"
using namespace bssl;
static constexpr size_t kLimbs=32/sizeof(BN_ULONG);
static constexpr BN_ULONG kGuard=static_cast<BN_ULONG>(0x9875281b599a3f20ull);
bool read_field(EC_FELEM* p) {
  std::string h;
  if(!(std::cin>>h)||h.size()!=64)return false;
  for(size_t j=0;j<EC_MAX_WORDS;++j)p->words[j]=j<kLimbs?0:kGuard;
  for(size_t j=0;j<64;++j) {
    char c=h[63-j]; if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;
    int v=c<='9'?c-'0':c-'a'+10;
    p->words[j/(2*sizeof(BN_ULONG))]|=static_cast<BN_ULONG>(v)<<(4*(j%(2*sizeof(BN_ULONG))));
  }
  return true;
}
std::string hex(const EC_FELEM&p) {
  static const char d[]="0123456789abcdef";
  std::string s(64,'0');
  for(size_t j=0;j<64;++j)
    s[63-j]=d[(p.words[j/(2*sizeof(BN_ULONG))]>>(4*(j%(2*sizeof(BN_ULONG)))))&15];
  return s;
}
template<typename T,size_t N> struct alignas(64) Guarded {
  uint64_t before=0x1111111111111111ULL;
  std::array<T,N> elems;
  uint64_t after=0xeeeeeeeeeeeeeeeeULL;
  bool ok() const { return before==0x1111111111111111ULL&&after==0xeeeeeeeeeeeeeeeeULL; }
};
int main(){
  const EC_GROUP* g=EC_group_sm2();
  unsigned n,mode;
  while(std::cin>>n>>mode) {
    if(n>8||mode>3||(!n&&mode!=3)||(n!=1&&mode!=3))return 1;
    Guarded<EC_JACOBIAN,8> input;
    Guarded<EC_AFFINE,8> output;
    memset(input.elems.data(),0,sizeof(input.elems));
    memset(output.elems.data(),0x63,sizeof(output.elems));
    for(unsigned j=0;j<n;++j)
      if(!read_field(&input.elems[j].X)||!read_field(&input.elems[j].Y)||!read_field(&input.elems[j].Z))return 2;
    const auto old_input=input.elems;
    const auto old_output=output.elems;
    int ok;
    auto &o=output.elems[0];
    if(mode==3) {
      ok=ec_jacobian_to_affine_batch(g,output.elems.data(),input.elems.data(),n);
    } else {
      ok=g->meth->point_get_affine_coordinates(g,&input.elems[0],mode==2?nullptr:&o.X,mode==1?nullptr:&o.Y);
    }
    if(!input.ok()||!output.ok()||memcmp(input.elems.data(),old_input.data(),sizeof(input.elems)))
      return 3;
    for(unsigned j=n;j<8;++j)
      if(memcmp(&output.elems[j],&old_output[j],sizeof(EC_AFFINE)))return 4;
    if(!ok){std::cout<<"FAIL\n";ERR_clear_error();continue;}
    if(mode==1&&memcmp(&o.Y,&old_output[0].Y,sizeof(EC_FELEM)))return 5;
    if(mode==2&&memcmp(&o.X,&old_output[0].X,sizeof(EC_FELEM)))return 6;
    std::cout<<"OK";
    for(unsigned j=0;j<n;++j){
      if(mode!=2)std::cout<<" "<<hex(output.elems[j].X);
      if(mode!=1)std::cout<<" "<<hex(output.elems[j].Y);
    }
    std::cout<<"\n";
  }
}
