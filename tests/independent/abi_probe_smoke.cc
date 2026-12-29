#include <cstdint>
#include <cstdio>
extern "C" int sm2_abi_probe(void* fn, uint64_t* out,
                             const uint64_t* a,const uint64_t* b);
extern "C" void good(uint64_t* out,const uint64_t* a,const uint64_t* b) {
 *out=*a+*b;
}
int main() {
 uint64_t a=1,b=2,r=0;
 int ok=sm2_abi_probe((void*)&good,&r,&a,&b);
 printf("ABI probe self-test %d result %lu\n",ok,r);
 return !ok || r!=3;
}
