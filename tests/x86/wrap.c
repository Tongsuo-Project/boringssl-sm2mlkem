#include <stdint.h>
#define WRAP(name, args, call) extern void sm2_x86_64_##name args; void test_##name args {sm2_x86_64_##name call;}
WRAP(mul_nohw,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAP(mul_adx,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAP(sqr_nohw,(uint64_t *o,const uint64_t*a),(o,a))
WRAP(sqr_adx,(uint64_t *o,const uint64_t*a),(o,a))
WRAP(point_double_nohw,(uint64_t *o,const uint64_t*a),(o,a))
WRAP(point_double_adx,(uint64_t *o,const uint64_t*a),(o,a))
WRAP(add,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAP(sub,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
#define WRAPRET(name, args, call) extern uint64_t sm2_x86_64_##name args; uint64_t test_##name args {return sm2_x86_64_##name call;}
WRAPRET(point_add_nohw,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAPRET(point_add_adx,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAPRET(point_add_affine_nohw,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAPRET(point_add_affine_adx,(uint64_t *o,const uint64_t*a,const uint64_t*b),(o,a,b))
WRAP(point_double_n_nohw,(uint64_t *o,const uint64_t*a,uint32_t n),(o,a,n))
WRAP(point_double_n_adx,(uint64_t *o,const uint64_t*a,uint32_t n),(o,a,n))
