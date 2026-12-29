#!/usr/bin/env python3
"""Targeted scalar boundary corpus for signed-radix64 variable multiplication.
Tests integrated native_review_runner pmul against independent affine ref.
"""
import random, subprocess, hashlib, sys
from native_review import P,N,G,mul,project,unproject,h,invert
rng=random.Random(0x64020261229)
ks={0,1,2,3,*[N-j for j in range(1,130)]}
for bit in range(0,256,6):
    for u in (0,1,30,31,32,33,62,63):
        for c in (0,1):
            if bit==0 and c:continue
            # Include a preceding carry bit immediately below the selected
            # window and both empty/nonempty higher prefixes.
            low=(c<<(bit-1)) if bit else 0
            highbits=256-(bit+6)
            highs=(0,rng.randrange(1<<highbits)) if highbits>0 else (0,)
            for hi in highs:
                k=(hi<<(bit+6))+(u<<bit)+low
                if k<N:ks.add(k)
# Verify recoding exact and distinct finite addition on the generated scalars
# independently of the native implementation.
for k in ks:
    ds=[]
    carry=0
    for i in range(43):
        u=(k>>(6*i))&63
        c=int(u>=32)
        d=u+carry-64*c
        assert abs(d)<=32
        ds.append(d);carry=c
    assert carry==0
    a=0
    for d in reversed(ds):
        a*=64
        if a%N and d%N:assert (a-d)%N and (a+d)%N
        a+=d
    assert a==k
rows=[];want=[]
points=[G,invert(G),mul(7,G),mul(rng.randrange(1,N),G)]
for k in sorted(ks):
    p=points[rng.randrange(len(points))]
    raw=project(p,rng.randrange(1,P))
    expected=mul(k,p)
    alias=rng.randrange(2)
    rows.append(f"pmul {alias} "+" ".join(map(h,raw))+" "+h(k))
    want.append(expected)
inp="\n".join(rows)+"\n"
out=subprocess.run(sys.argv[1:],input=inp,text=True,check=True,capture_output=True).stdout
actual=out.splitlines();assert len(actual)==len(want)
for i,(line,e) in enumerate(zip(actual,want)):
    p=unproject(tuple(int(z,16) for z in line.split()))
    assert p==e, f"row {i}: {rows[i]} expected {e}, got {p}"
print(f"PASS {len(rows)} signed-radix64 targeted scalar cases")
print("input SHA256",hashlib.sha256(inp.encode()).hexdigest())
print("output SHA256",hashlib.sha256(out.encode()).hexdigest())
