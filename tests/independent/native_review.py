#!/usr/bin/env python3
"""Independent SM2 raw field/point differential, canonical Montgomery residues.

Generates deterministic valid inputs, including unusual carry boundaries,
in-place aliasing, duplicate points represented with different projective Z,
inverse pairs, infinity, and scalar window edges. Compares native integrated
BoringSSL computations to Python integer arithmetic. No BSSL reference
implementation or candidate code is imported by the reference.
"""
import argparse
import hashlib
import random
import subprocess
import tempfile
from collections import Counter

P = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF
N = 0xFFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFF7203DF6B21C6052B53BBF40939D54123
A = P - 3
B = 0x28E9FA9E9D9F5E344D5A9E4BCF6509A7F39789F515AB8F92DDBCBD414D940E93
G = (0x32C4AE2C1F1981195F9904466A39C9948FE30BBFF2660BE1715A4589334C74C7,
     0xBC3736A2F4F6779C59BDCEE36B692153D0A9877CC62A474002DF32E52139F0A0)
R = 1 << 256
RI = pow(R, -1, P)

def h(x):
    return f"{x:064x}"

def mont(x):
    return x * R % P

def add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    x, y = p
    xx, yy = q
    if x == xx:
        if (y + yy) % P == 0:
            return None
        assert y == yy
        k = (3*x*x + A) * pow(2*y, -1, P) % P
    else:
        k = (yy-y) * pow(xx-x, -1, P) % P
    rx = (k*k-x-xx) % P
    return rx, (k*(x-rx)-y) % P

def double(p):
    return add(p,p)

def mul(k,p):
    out = None
    while k:
        if k & 1:
            out = add(out,p)
        p = double(p)
        k >>= 1
    return out

def project(p,z):
    if p is None:
        # Infinity representation has Z=0; BoringSSL does not require X/Y.
        if z == 1:
            return (0,0,0)
        # Internal Jacobian contract treats any X,Y with Z=0 as infinity.
        return (mont(z), mont(z*z+1), 0)
    return tuple(map(mont, (p[0]*z*z % P, p[1]*z*z*z % P, z)))

def invert(p):
    return None if p is None else (p[0],(-p[1])%P)

def unproject(raw):
    assert all(0 <= t < P for t in raw), "non-canonical coordinate"
    x,y,z = (t*RI % P for t in raw)
    if z == 0:
        return None
    zi = pow(z,-1,P)
    p = (x*zi*zi % P, y*zi*zi*zi % P)
    assert (p[1]**2-p[0]**3-A*p[0]-B)%P==0, "not on curve"
    return p

def inputs(rng, random_field, random_point):
    # arbitrary raw representatives with long multiplication carries,
    # SM2's nonuniform modulus limbs, Montgomery 1, and carry transitions.
    words = {0,1,2,3,P-1,P-2,P-3,R%P,R*R%P,RI}
    for i in range(0,256,32):
        for j in (-1,0,+1):
            v = (1<<i)+j
            if 0<=v<P:
                words.add(v)
            v = P-v
            if 0<=v<P:
                words.add(v)
    for s in ("aaaaaaaaaaaaaaaa", "5555555555555555","ffffffff00000000",
              "00000000ffffffff","fffffffffffffffe","ffffffffffffffff"):
        words.add(int(s*4,16)%P)
    edges=sorted(words)
    def field_pair(a,b):
        for op, val in (("mul", a*b*RI%P),("add",(a+b)%P),
                        ("sub",(a-b)%P),("selfmul",a*a*RI%P),("sqr",a*a*RI%P),
                        ("neg",-a%P)):
            for alias in range(3):
                yield f"{op} {alias} {h(a)} {h(b)}", val, False
    for a in edges:
        for b in edges:
            yield from field_pair(a,b)
    for _ in range(random_field):
        yield from field_pair(rng.randrange(P),rng.randrange(P))

    assert mul(N,G) is None and (G[1]*G[1]-G[0]**3-A*G[0]-B)%P == 0
    def point_case(op,p,q,z1,z2):
        pp=project(p,z1)
        qp=project(q,z2)
        expected=add(p,q) if op=="padd" else double(p)
        for alias in range(3):
            yield f"{op} {alias} " + " ".join(map(h, pp+qp)), expected, True

    points=[None,G,invert(G)]+[mul(i,G) for i in (2,3,4,8,16,31,64,127,128)]
    # All finite pairs, plus infinity and equal opposite points with rescaling.
    for p in points:
        for q in points:
            yield from point_case("padd",p,q,rng.randrange(1,P),rng.randrange(1,P))
        for q in (p,invert(p)):
            yield from point_case("padd",p,q,1,1)
            yield from point_case("padd",p,q,1,P-1)
        yield from point_case("pdbl",p,None,rng.randrange(1,P),1)
        yield from point_case("psame",p,None,rng.randrange(1,P),1)

    def scalar_case(op,k,p):
        pp=project(p,rng.randrange(1,P))
        expected=mul(k,G if op=="pbase" else p)
        for alias in (0,1):
            yield f"{op} {alias} " + " ".join(map(h,pp)) + f" {h(k)}",expected,True
    # Signed recoding edge cases at public deterministic windows, final
    # carry into 37th 7-bit window, order-1, canonical zero.
    scalars={0,1,2,3,N-1,N-2,N-3, (1<<256)-N,1<<255}
    for i in range(0,256,5):
        for j in (-1,0,1):
            v=(1<<i)+j
            if 0<=v<N: scalars.add(v)
            if 0<=N-1-v<N: scalars.add(N-1-v)
    for i in range(0,256,7):
        for d in (31,32,33,63,64,65,127,128,129):
            for j in (-1,0,1):
                v=(d<<i)+j
                if 0<=v<N: scalars.add(v)
    for k in sorted(scalars):
        yield from scalar_case("pbase",k,G)
    # SM2 n%32=3: k=n-6 is a finite equal-point add in signed w5
    # Booth recoding (A=n-3, d=-3). Test all nearby scalars too.
    for k in (0,1,2,3,*[N-i for i in range(1,65)],1<<255,1<<252,0x7f7f7f7f):
        for p in (None,G,invert(G),mul(7,G)):
            yield from scalar_case("pmul",k,p)

    for _ in range(random_point):
        p=mul(rng.randrange(1,N),G)
        q=mul(rng.randrange(1,N),G)
        yield from point_case("padd",p,q,rng.randrange(1,P),rng.randrange(1,P))
        yield from point_case("padd",p,p,rng.randrange(1,P),rng.randrange(1,P))
        yield from point_case("padd",p,invert(p),rng.randrange(1,P),rng.randrange(1,P))
        yield from point_case("pdbl",p,q,rng.randrange(1,P),rng.randrange(1,P))
        k=rng.randrange(N)
        yield from scalar_case("pmul",k,p)
        yield from scalar_case("pbase",k,G)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("runner")
    ap.add_argument("--random-field",type=int,default=10000)
    ap.add_argument("--random-point",type=int,default=100)
    ap.add_argument("--save",default=None)
    a=ap.parse_args()
    rng=random.Random(0x20261229)
    counts=Counter()
    expect=[]
    ih=hashlib.sha256()
    with tempfile.TemporaryFile(mode="w+b") as f, tempfile.TemporaryFile(mode="w+b") as out:
        for cmd,e,ispoint in inputs(rng,a.random_field,a.random_point):
            row=(cmd+"\n").encode("ascii")
            f.write(row)
            ih.update(row)
            expect.append((cmd,e,ispoint))
            counts[cmd.split()[0]]+=1
        f.seek(0)
        cp=subprocess.run([a.runner],stdin=f,stdout=out)
        if cp.returncode:
            raise RuntimeError(f"runner exited {cp.returncode}")
        out.seek(0)
        oh=hashlib.sha256()
        for i,(cmd,e,ispoint) in enumerate(expect):
            line=out.readline()
            oh.update(line)
            try:
                v=tuple(map(lambda s:int(s,16),line.split()))
                if ispoint:
                    assert len(v)==3, "point width"
                    got=unproject(v)
                else:
                    assert len(v)==1, "field width"
                    got=v[0]
                assert got==e, f"{got=!r} {e=!r}"
            except Exception as exc:
                raise AssertionError(f"row {i+1}: {cmd}\n{line=!r}\n{exc}") from exc
        assert not out.read(1), "unexpected output"
        result=f"PASS {sum(counts.values())} comparisons\ncounts {dict(counts)}\ninput SHA256 {ih.hexdigest()}\noutput SHA256 {oh.hexdigest()}"
        print(result)
        if a.save:
            with open(a.save,"w") as l:l.write(result+"\n")

if __name__=="__main__":
    main()
