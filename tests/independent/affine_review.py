#!/usr/bin/env python3
"""Affine conversion differential: independent RFC 8998 reference."""
import sys, subprocess, random, hashlib
from collections import Counter
from native_review import P,N,G, R, RI, mont, mul, project, h
rng=random.Random(20261229)
# Reuse diverse public point multiples, vary all projective z independently.
points=[G]+[mul(rng.randrange(1,N),G) for _ in range(31)]
zs={0,1,2,3,P-1,P-2,P-3,R%P,R*R%P,RI}
for i in range(0,256,16):
    for off in (-1,0,1):
        z=(1<<i)+off
        if 0<=z<P: zs.add(z)
        if 0<=P-z<P: zs.add(P-z)
rows=[]; expected=[]; counts=Counter()
def case(mode, ps, zs):
    inf=any(p is None for p in ps)
    inp=f"{len(ps)} {mode}"+"".join(" "+" ".join(map(h,project(p,z))) for p,z in zip(ps,zs))
    if inf: out="FAIL"
    else:
        out="OK"+"".join((" "+h(mont(p[0])) if mode!=2 else "") +
                         (" "+h(mont(p[1])) if mode!=1 else "") for p in ps)
    rows.append(inp); expected.append(out); counts[mode]+=1
case(3,[],[])
for z in sorted(zs|{rng.randrange(1,P) for _ in range(10000)}):
    p=points[rng.randrange(len(points))] if z else None
    for mode in (0,1,2): case(mode,[p],[z or rng.randrange(1,P)])
for _ in range(1000):
    n=rng.randrange(1,9)
    ps=[points[rng.randrange(len(points))] if rng.randrange(10) else None for i in range(n)]
    case(3,ps,[rng.randrange(1,P) for _ in ps])
inp="\n".join(rows)+"\n"
out=subprocess.run([sys.argv[1]],input=inp,text=True,check=True,capture_output=True).stdout
actual=out.splitlines()
assert len(actual)==len(expected),(len(actual),len(expected))
for i,(a,b) in enumerate(zip(actual,expected)):
    assert a==b, f"row {i}: {rows[i]}\nactual: {a}\nexpected: {b}"
print(f"PASS {len(expected)} affine cases")
print(f"counts xy/x/y/batch: {[counts[i] for i in range(4)]}")
print("input SHA256",hashlib.sha256(inp.encode()).hexdigest())
print("output SHA256",hashlib.sha256(out.encode()).hexdigest())
