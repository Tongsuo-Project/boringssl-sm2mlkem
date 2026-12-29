// Deterministic local smoke driver for the libFuzzer callback. Not a coverage-
// guided campaign, and not a substitute for libFuzzer/ASan CI.
#include <openssl/bytestring.h>
#include "ssl/internal.h"
#include <cstdio>
#include <cstdint>
#include <random>
#include <vector>
extern "C" int LLVMFuzzerTestOneInput(const uint8_t*,size_t);
int main(){
  // Create one structurally valid client share and corresponding server share.
  // The fuzzer's decapsulation key is independent; implicit rejection is expected.
  auto a=bssl::SSLKeyShare::Create(4590),b=bssl::SSLKeyShare::Create(4590);
  bssl::ScopedCBB pk,ct; bssl::Array<uint8_t> secret; uint8_t alert=0;
  if(!a||!b||!CBB_init(pk.get(),0)||!CBB_init(ct.get(),0)||!a->Generate(pk.get())||
      !b->Encap(ct.get(),&secret,&alert,bssl::Span<const uint8_t>(CBB_data(pk.get()),CBB_len(pk.get()))))return 1;
  std::vector<uint8_t> client={0},server={1};
  client.insert(client.end(),CBB_data(pk.get()),CBB_data(pk.get())+CBB_len(pk.get()));
  server.insert(server.end(),CBB_data(ct.get()),CBB_data(ct.get())+CBB_len(ct.get()));
  std::mt19937 rng(4590);size_t count=0;
  for(auto *seed:{&client,&server}){
    LLVMFuzzerTestOneInput(seed->data(),seed->size());++count;
    for(unsigned i=0;i<128;i++){
      auto v=*seed;size_t at=1+(rng()%(v.size()-1));v[at]^=uint8_t(1u<<(rng()%8));
      LLVMFuzzerTestOneInput(v.data(),v.size());++count;
    }
    for(size_t n:{size_t(1),size_t(2),size_t(64),size_t(65),size_t(66),seed->size()-1,seed->size()+1,seed->size()+64}){
      auto v=*seed;v.resize(n);LLVMFuzzerTestOneInput(v.data(),v.size());++count;
    }
  }
  for(unsigned i=0;i<128;i++){std::vector<uint8_t> v(1+rng()%1600);for(auto &x:v)x=uint8_t(rng());LLVMFuzzerTestOneInput(v.data(),v.size());++count;}
  std::printf("PASS local smoke: %zu inputs (deterministic seed 4590; includes fresh honest share seeds)\n",count);
}
