import random,ctypes
P=0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF
R=1<<256
IR=pow(R,-1,P)
L=ctypes.CDLL(str(__import__('pathlib').Path(__file__).resolve().parent/'sm2-test.so'))
W=ctypes.c_uint64*4
def a(x): return W(*[(x>>(64*i))&((1<<64)-1) for i in range(4)])
def n(x): return sum(t<<(64*i) for i,t in enumerate(x))
random.seed(0xb055)
special=[0,1,2,P-1,P-2,1<<63,1<<64,1<<127,1<<128,1<<191,1<<192,1<<255]
pairs=[(x,y)for x in special for y in special]+[(random.randrange(P),random.randrange(P)) for _ in range(100000)]
for name in ('nohw','adx'):
 mul=getattr(L,'test_mul_'+name); sqr=getattr(L,'test_sqr_'+name)
 for x,y in pairs:
  z=x*y*IR%P
  q=a(0); mul(q,a(x),a(y)); assert n(q)==z,(name,'mul',hex(x),hex(y),hex(n(q)),hex(z))
  q=a(x); mul(q,q,a(y)); assert n(q)==z,(name,'alias1')
  q=a(y); mul(q,a(x),q); assert n(q)==z,(name,'alias2')
  z=x*x*IR%P
  q=a(0); sqr(q,a(x)); assert n(q)==z,(name,'sqr',hex(x),hex(n(q)),hex(z))
  q=a(x); sqr(q,q); assert n(q)==z,(name,'sqr_alias')
 print(name, 'PASS',len(pairs),'cases x 5 comparisons')
