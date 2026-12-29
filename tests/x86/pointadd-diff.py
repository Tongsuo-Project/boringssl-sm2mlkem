exec(open(__import__('pathlib').Path(__file__).resolve().parent/'double-diff.py').read().split('random.seed(93)')[0])
random.seed(1082)
points=[]
a=G
for i in range(10000):
 z=random.randrange(1,P)
 points.append((a[0],a[1],z))
 a=add(a,G)
def jac(a,z):return (a[0]*z*z%P,a[1]*z*z*z%P,z)
for name in ('nohw','adx'):
 for mixed in (False,True):
  fn=getattr(L,'test_point_add'+('_affine' if mixed else '')+'_'+name); fn.restype=ctypes.c_uint64
  for i,x in enumerate(points):
   y=points[(i*389)%len(points)]
   a=x[:2];b=y[:2]
   cases=(b,a,(a[0],P-a[1]))
   # For the main 10000 tests use different positions, plus 200 finite equal
   # and 200 finite inverse to check flags and zero-Z result.
   for b in cases[:1 if i>=200 else 3]:
    ja=jac(a,x[2]);jb=jac(b,1 if mixed else y[2])
    if mixed:assert jb[2]==1
    want=add(a,b)
    eq=(a==b)
    aa=arr(ja);bb=arr(jb);oo=arr((0,0,0));flag=fn(oo,aa,bb)
    assert flag==eq,(name,mixed,'eq',i,flag,eq)
    if not eq:assert f(raw(oo))==want,(name,mixed,'add',i,a,b,f(raw(oo)),want)
    aa=arr(ja);bb=arr(jb);flag2=fn(aa,aa,bb)
    assert flag2==flag and tuple(aa)==tuple(oo),(name,mixed,'alias1',i)
    aa=arr(ja);bb=arr(jb);flag2=fn(bb,aa,bb)
    assert flag2==flag and tuple(bb)==tuple(oo),(name,mixed,'alias2',i)
  print(name,'mixed' if mixed else 'Jacobian','PASS 10400 pairs, equality flags and inverse results; both aliases')
