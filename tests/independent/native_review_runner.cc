// Independent differential test driver for BoringSSL's SM2 native backend.
// Not linked into production. Values are canonical raw Montgomery residues.
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <string>
#include <stdexcept>
#include <array>
#include "crypto/fipsmodule/ec/internal.h"
using namespace bssl;
constexpr size_t kLimbs = 32 / sizeof(BN_ULONG);
static constexpr BN_ULONG kSentinel = static_cast<BN_ULONG>(0xca5e4badd1235678ULL);
// Test naturally word-aligned inputs which are deliberately not SIMD aligned.
// Callers cannot assume 16- or 32-byte alignment merely from EC_FELEM.
template<class T> struct alignas(64) Guarded {
  uint64_t before = 0x72cc1af66217b859ULL;
  T value;
  uint64_t after = 0xbd9134b78adef013ULL;
  bool ok() const { return before==0x72cc1af66217b859ULL &&
                           after==0xbd9134b78adef013ULL; }
};
static_assert(offsetof(Guarded<EC_FELEM>,value)==8, "field alignment");
static_assert(offsetof(Guarded<EC_JACOBIAN>,value)==8, "point alignment");

static int hex(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  throw std::runtime_error("bad hex");
}
static void parse(std::string s, BN_ULONG *out) {
  if (s.size() != 64) throw std::runtime_error("word width");
  for (size_t i = 0; i < EC_MAX_WORDS; ++i)
    out[i] = i < kLimbs ? 0 : kSentinel;
  for (size_t j = 0; j < 64; ++j) {
    size_t i = 63 - j;
    out[j / (2 * sizeof(BN_ULONG))] |= static_cast<BN_ULONG>(hex(s[i]))
         << (4 * (j % (2 * sizeof(BN_ULONG))));
  }
}
static std::string print(const BN_ULONG *a) {
  static constexpr char digits[] = "0123456789abcdef";
  std::string s(64, '0');
  for (size_t j = 0; j < 64; j++) {
    s[63-j] = digits[(a[j/(2*sizeof(BN_ULONG))] >>
                  (4*(j%(2*sizeof(BN_ULONG))))) & 15];
  }
  return s;
}
static bool tail_ok(const BN_ULONG* a) {
  for (size_t i = kLimbs; i < EC_MAX_WORDS; ++i)
    if (a[i] != kSentinel) return false;
  return true;
}
static bool read_field(EC_FELEM* p) {
  std::string s;
  if (!(std::cin >> s)) return false;
  parse(s,p->words);
  return true;
}
static bool read_point(EC_JACOBIAN* p) {
  return read_field(&p->X) && read_field(&p->Y) && read_field(&p->Z);
}
static void set_out(EC_FELEM *a) { parse(std::string(64,'0'),a->words); }
static void set_out(EC_JACOBIAN *p) {
  set_out(&p->X); set_out(&p->Y); set_out(&p->Z);
}
static void write_point(const EC_JACOBIAN* r) {
  // Unlike raw field arithmetic, point routines may legally copy whole
  // EC_FELEM objects including unused tail words. Only canonical
  // coordinate range is checked by the independent Python reference.
  std::cout<<print(r->X.words)<<' '<<print(r->Y.words)<<' '
           <<print(r->Z.words)<<'\n';
}
int main() {
  std::ios::sync_with_stdio(false);
  const EC_GROUP *g=EC_group_sm2();
  if (!g || g->field.N.width != kLimbs || g->order.N.width != kLimbs)
    return 2;
  std::string op;
  int alias;
  size_t row=0;
  try {
    while(std::cin>>op>>alias) {
      row++;
      if(op=="mul"||op=="selfmul"||op=="sqr"||op=="add"||op=="sub"||op=="neg") {
        Guarded<EC_FELEM> aa,bb,rr; EC_FELEM &a=aa.value,&b=bb.value,&out=rr.value; set_out(&out);
        if(!read_field(&a)||!read_field(&b))return 3;
        EC_FELEM *r=alias==1?&a:alias==2?&b:&out;
        const EC_FELEM orig_a=a,orig_b=b;
        if(op=="mul")ec_felem_mul(g,r,&a,&b);
        else if(op=="selfmul")ec_felem_mul(g,r,&a,&a);
        else if(op=="sqr")ec_felem_sqr(g,r,&a);
        else if(op=="add")ec_felem_add(g,r,&a,&b);
        else if(op=="sub")ec_felem_sub(g,r,&a,&b);
        else ec_felem_neg(g,r,&a);
        if(!aa.ok()||!bb.ok()||!rr.ok()||!tail_ok(r->words))throw std::runtime_error("field overwrite");
        if((alias!=1 && memcmp(&a,&orig_a,sizeof(a)))||
           (alias!=2 && memcmp(&b,&orig_b,sizeof(b))))throw std::runtime_error("mutated const field");
        std::cout<<print(r->words)<<'\n';
      } else if(op=="padd" || op=="pdbl" || op=="psame") {
        Guarded<EC_JACOBIAN> pp,qq,rr; EC_JACOBIAN &p=pp.value,&q=qq.value,&out=rr.value; set_out(&out);
        if(!read_point(&p)||!read_point(&q))return 4;
        EC_JACOBIAN* r=alias==1?&p:alias==2?&q:&out;
        const EC_JACOBIAN op_copy=p,oq_copy=q;
        if(op=="pdbl")g->meth->dbl(g,r,&p);
        else if(op=="psame")g->meth->add(g,r,&p,&p);
        else g->meth->add(g,r,&p,&q);
        if((alias!=1 && memcmp(&p,&op_copy,sizeof(p)))||
           (alias!=2 && memcmp(&q,&oq_copy,sizeof(q))))throw std::runtime_error("mutated const point");
        if(!pp.ok()||!qq.ok()||!rr.ok())throw std::runtime_error("point overwrite");
        write_point(r);
      } else if(op=="pmul"||op=="pbase") {
        Guarded<EC_JACOBIAN> pp,rr; EC_JACOBIAN &p=pp.value,&out=rr.value; set_out(&out);
        EC_SCALAR s;
        std::string sh;
        if(!read_point(&p)||!(std::cin>>sh))return 5;
        parse(sh,s.words);
        const EC_SCALAR s_copy=s;
        EC_JACOBIAN *r=alias==1?&p:&out;
        const EC_JACOBIAN p_copy=p;
        if(op=="pmul") {
          if(!ec_point_mul_scalar(g,r,&p,&s))
            throw std::runtime_error("pmul rejected");
        } else if(!ec_point_mul_scalar_base(g,r,&s))
          throw std::runtime_error("pbase rejected");
        if(memcmp(&s,&s_copy,sizeof(s)) || (alias!=1 && memcmp(&p,&p_copy,sizeof(p))))
          throw std::runtime_error("mutated const scalar/point");
        if(!pp.ok()||!rr.ok())throw std::runtime_error("point overwrite");
        write_point(r);
      } else throw std::runtime_error("unknown operation");
    }
  } catch(const std::exception& e) {
    std::cerr<<"row "<<row<<": "<<op<<": "<<e.what()<<'\n'; return 1;
  }
  return 0;
}
