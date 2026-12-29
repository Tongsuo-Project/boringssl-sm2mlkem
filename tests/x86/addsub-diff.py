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
for name in ('add','sub'):
 fn=getattr(L,'test_'+name)
 for x,y in pairs:
  z=(x+y if name=='add' else x-y)%P
  q=a(0); fn(q,a(x),a(y)); assert n(q)==z,(name,hex(x),hex(y),hex(n(q)),hex(z))
  q=a(x); fn(q,q,a(y)); assert n(q)==z,(name,'alias1')
  q=a(y); fn(q,a(x),q); assert n(q)==z,(name,'alias2')
 print(name,'PASS',len(pairs),'cases x3 comparisons')
