#!/usr/bin/env python3
"""Native incomplete raw point-add differential: result and ABI, not wrappers."""
import os, random, hashlib, subprocess, sys
from collections import Counter
from native_review import P,N,R,RI,G,mul,add,invert,unproject,project,h
rng=random.Random(20261229)
rows=[]; expects=[]
def case(mixed,p,q,z1,z2):
    pp=project(p,z1); qp=project(q,1 if mixed else z2)
    # Mixed affine raw has no infinity representation for q.
    if mixed and q is None:return
    # Distinct finite equality/inverse tests include rescaled projective points.
    X,Y,Z=pp;U,V,W=qp
    def ordinary(t):return t*RI%P
    X,Y,Z,U,V,W=map(ordinary,(X,Y,Z,U,V,W))
    eq=int((U*Z**2-X*W**2)%P==0 and (V*Z**3-Y*W**3)%P==0)
    expected=add(p,q)
    skip=p is None or q is None or p==q
    for alias in range(3):
        rows.append(f"{int(mixed)} {alias} "+" ".join(map(h,pp+qp[:2 if mixed else 3])))
        expects.append((eq,expected,skip,mixed))
points=[None,G,invert(G)]+[mul(i,G) for i in (2,3,4,8,16,31,64,127,128)]
for p in points:
    for q in points:
        for mixed in (False,True):
            case(mixed,p,q,rng.randrange(1,P),rng.randrange(1,P))
for _ in range(int(os.environ.get("SM2_RAW_RANDOM","2000"))):
    p=mul(rng.randrange(1,N),G)
    q=mul(rng.randrange(1,N),G)
    z=rng.randrange(1,P)
    for mixed in (False,True):
        case(mixed,p,q,z,rng.randrange(1,P))
        case(mixed,p,p,z,rng.randrange(1,P))
        case(mixed,p,invert(p),z,rng.randrange(1,P))
inp="\n".join(rows)+"\n"
out=subprocess.run(sys.argv[1:],input=inp,text=True,check=True,capture_output=True).stdout
assert len(out.splitlines())==len(expects)
count=Counter()
for i,(line,(eq,expected,skip,mixed)) in enumerate(zip(out.splitlines(),expects)):
    flag,x,y,z=line.split()
    actual=tuple(int(t,16) for t in (x,y,z))
    assert int(flag)==eq or (int(flag)==2 and mixed),f"bad flag row {i}: {rows[i]} {line}, expected {eq}"
    assert all(0<=v<P for v in actual),f"non-canonical output row {i}"
    if not skip:
        assert unproject(actual)==expected,f"bad raw point row {i}: {rows[i]} {line}"
        count['point comparison']+=1
    else: count['raw exceptional (eq/canonical/ABI only)']+=1
print(f"PASS {len(expects)} raw point-add + ABI cases")
print(count)
print("input SHA256",hashlib.sha256(inp.encode()).hexdigest())
print("output SHA256",hashlib.sha256(out.encode()).hexdigest())
