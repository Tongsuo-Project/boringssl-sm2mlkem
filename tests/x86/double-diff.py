import ctypes,random
P=0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF
R=1<<256; IR=pow(R,-1,P)
G=(0x32C4AE2C1F1981195F9904466A39C9948FE30BBFF2660BE1715A4589334C74C7,0xBC3736A2F4F6779C59BDCEE36B692153D0A9877CC62A474002DF32E52139F0A0)
L=ctypes.CDLL(str(__import__('pathlib').Path(__file__).resolve().parent/'sm2-test.so'))
W=ctypes.c_uint64*12
def arr(x):return W(*[((q*R%P)>>(64*i))&((1<<64)-1) for q in x for i in range(4)])
def raw(x):return tuple(sum(x[4*j+i]<<(64*i) for i in range(4)) * IR %P for j in range(3))
def f(x):
 X,Y,Z=x
 if not Z:return None
 inv=pow(Z,-1,P)
 return (X*inv**2%P,Y*inv**3%P)
def add(a,b):
 if a is None:return b
 if b is None:return a
 x,y=a;u,v=b
 if x==u and y!=v:return None
 if x==u:
  if not y:return None
  s=(3*x*x-3)*pow(2*y,-1,P)%P
 else:s=(v-y)*pow(u-x,-1,P)%P
 X=(s*s-x-u)%P
 return (X,(s*(x-X)-y)%P)
random.seed(93)
points=[]
a=G
for i in range(10000):
 z=random.randrange(1,P)
 points.append((a[0]*z*z%P,a[1]*z*z*z%P,z))
 a=add(a,G)
points.extend([(0,0,0),(1,1,0),(0,0,1)])
for name in ('nohw','adx'):
 double=getattr(L,'test_point_double_'+name)
 for x in points:
  want=add(f(x),f(x))
  buf=arr(x); o=arr((0,0,0));double(o,buf)
  y=f(raw(o)); assert y==want,(name,x,y,want,raw(o))
  double(buf,buf); assert f(raw(buf))==want,(name,'alias',x)
 print(name,'PASS',len(points),'including all aliased')
