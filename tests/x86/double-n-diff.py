exec(open(__import__('pathlib').Path(__file__).resolve().parent/'double-diff.py').read().split('random.seed(93)')[0])
random.seed(834)
a=G
for i in range(1000):
 x=jac=(a[0],a[1],1)
 z=random.randrange(1,P);x=(a[0]*z*z%P,a[1]*z*z*z%P,z)
 for name in ('nohw','adx'):
  fn=getattr(L,'test_point_double_n_'+name); single=getattr(L,'test_point_double_'+name)
  for n in (0,1,5,6,7):
   aa=arr(x);oo=arr((0,0,0));fn(oo,aa,n); fn(aa,aa,n)
   assert tuple(oo)==tuple(aa),(name,i,n,'alias')
   want=a; expect=arr(x)
   for j in range(n):
    single(expect,expect);want=add(want,want)
   assert tuple(expect)==tuple(oo) and want==f(raw(oo)),(name,i,n)
 a=add(a,G)
 print('',end='')
print('PASS 1000 rescaled points, counts 0,1,5,6,7, ADX+NOHW, alias and independent affine')
