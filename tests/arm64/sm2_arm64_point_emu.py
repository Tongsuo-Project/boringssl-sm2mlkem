#!/usr/bin/env python3
"""Actual AArch64 instruction emulation of the compact point-double kernel.

Includes raw (incomplete) point-add, with equality flag independently
checked. Not a native benchmark or exhaustive CT proof. Uses Unicorn 2.1.4; compare
with independent Python affine-curve arithmetic, check aliasing, canaries,
callee-saved registers, and instrumented PC/address trace on a sample.
"""
import argparse, random
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn import arm64_const as R
from sm2_arm64_field_emu import Runner, P, RADIX, RINV, PAGE, TEST, SP, SENTINEL

A = -3
B = int("28E9FA9E9D9F5E344D5A9E4BCF6509A7F39789F515AB8F92DDBCBD414D940E93", 16)
G = (int("32C4AE2C1F1981195F9904466A39C9948FE30BBFF2660BE1715A4589334C74C7", 16),
     int("BC3736A2F4F6779C59BDCEE36B692153D0A9877CC62A474002DF32E52139F0A0", 16))
def add(p,q):
    if p is None: return q
    if q is None: return p
    x1,y1=p;x2,y2=q
    if x1==x2:
        if (y1+y2)%P==0:return None
        s=(3*x1*x1+A)*pow(2*y1,-1,P)%P
    else:
        s=(y2-y1)*pow(x2-x1,-1,P)%P
    x3=(s*s-x1-x2)%P
    y3=(s*(x1-x3)-y1)%P
    return x3,y3

def mont(p,z):
    if p is None:
        return (0,0,0)
    x,y=p
    return x*z*z*RADIX%P,y*z*z*z*RADIX%P,z*RADIX%P

def affine(p):
    x,y,z=map(lambda a:a*RINV%P,p)
    if z==0:return None
    iz=pow(z,-1,P)
    return x*iz**2%P,y*iz**3%P

def invoke(r, pt, alias=0, trace=False, other=None, mixed=False):
    name=("sm2_arm64_point_add_affine_raw" if mixed else
          "sm2_arm64_point_add_raw" if other is not None else "sm2_arm64_point_double")
    ap,bp=TEST+0x100,TEST+0x200
    op=(TEST+0x300,ap,bp)[alias]
    initial=bytearray(b"\xa5"*PAGE)
    initial[0x100:0x160]=b"".join(x.to_bytes(32,"little") for x in pt)
    if other is not None:
        initial[0x200:0x200+len(other)*32]=b"".join(x.to_bytes(32,"little") for x in other)
    r.uc.mem_write(TEST,bytes(initial))
    r.uc.reg_write(R.UC_ARM64_REG_X0,op)
    r.uc.reg_write(R.UC_ARM64_REG_X2,bp)
    r.uc.reg_write(R.UC_ARM64_REG_X1,ap)
    r.uc.reg_write(R.UC_ARM64_REG_SP,SP)
    r.uc.reg_write(R.UC_ARM64_REG_LR,SENTINEL)
    scratch_size=256 if mixed else 384 if other is not None else 128
    r.uc.mem_write(SP-scratch_size,b"\xa5"*scratch_size)
    for a,b in zip(r.regs,r.regvals):r.uc.reg_write(a,b)
    for a,b in zip(r.dregs,r.dvals):r.uc.reg_write(a,b)
    pc=[];mem=[];hooks=[]
    if trace:
        # Untraced point-double invocations share local field helpers,
        # so flush translated blocks before installing trace hooks.
        r.uc.ctl_flush_tb()
        hooks.append(r.uc.hook_add(UC_HOOK_CODE,lambda uc,addr,size,data:pc.append((addr,size))))
        hooks.append(r.uc.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,lambda uc,access,addr,size,value,data:mem.append((access,addr,size))))
    try:
        r.uc.emu_start(r.syms[name],SENTINEL,count=15000)
    finally:
        for h in hooks:r.uc.hook_del(h)
    assert r.uc.reg_read(R.UC_ARM64_REG_PC)==SENTINEL
    assert r.uc.reg_read(R.UC_ARM64_REG_SP)==SP
    assert not any(r.uc.mem_read(SP-scratch_size,scratch_size)), "uncleared stack scratch"
    assert all(r.uc.reg_read(reg)==v for reg,v in zip(r.regs,r.regvals))
    assert all(r.uc.reg_read(reg)==v for reg,v in zip(r.dregs,r.dvals))
    raw=bytes(r.uc.mem_read(TEST,PAGE));i=op-TEST
    assert raw[:i]==initial[:i] and raw[i+96:]==initial[i+96:], "canary"
    got=tuple(int.from_bytes(raw[j:j+32],"little") for j in range(i,i+96,32))
    assert all(0<=x<P for x in got),"noncanonical result"
    return got,(pc,mem),r.uc.reg_read(R.UC_ARM64_REG_X0)

def add_tests(r, count):
    rng=random.Random(0x4144445f534d32)
    infinity = (P-1,1,0)
    inputs=[]
    # Nontrivial equal/opposite points with distinct projective encodings,
    # either or both infinity, and finite unequal inputs.
    for z in (1,2,3,(1<<32)-1,1<<32,(1<<64)-1,1<<64,P//2,P-2,P-1):
        a=mont(G,z)
        b=mont(G,P-z)
        inputs.extend([(a,b),(a,mont((G[0],-G[1]%P),P-z)),
                       (a,infinity),(infinity,b),(infinity,infinity),
                       (a,mont(add(G,G),z))])
    p,q=G,add(G,G)
    for i in range(count):
        a=mont(p,rng.randrange(1,P))
        mode=i%8
        if mode==0:b=mont(p,rng.randrange(1,P))
        elif mode==1:b=mont((p[0],-p[1]%P),rng.randrange(1,P))
        elif mode==2:b=(rng.randrange(P),rng.randrange(P),0)
        elif mode==3:
            a=(rng.randrange(P),rng.randrange(P),0)
            b=mont(q,rng.randrange(1,P))
        else:b=mont(q,rng.randrange(1,P))
        inputs.append((a,b))
        p=add(p,G)
        q=add(q,add(G,G))
    traces={}
    for i,(a,b) in enumerate(inputs):
        ap,bp=affine(a),affine(b)
        # Cross-multiplication equality also defines a flag for infinity;
        # it has full meaning only if both inputs are finite.
        flag=(a[0]*b[2]**2-b[0]*a[2]**2)%P==0 and (a[1]*b[2]**3-b[1]*a[2]**3)%P==0
        for alias in range(3):
            traced=i<32
            got,trace,eq=invoke(r,a,alias,traced,b)
            assert eq==flag,(i,alias,eq,flag)
            if ap is not None and bp is not None and not flag:
                assert affine(got)==add(ap,bp),(i,alias,"raw add")
            # Model required, CT caller-side selection semantics. This is not
            # a test of production C glue; all raw arithmetic is emulated.
            if flag and ap is not None and bp is not None:
                got,_,_=invoke(r,a)
            if bp is None:got=a
            if ap is None:got=b
            assert affine(got)==add(ap,bp),(i,alias,"complete add")
            if traced:
                if alias in traces:
                    assert trace==traces[alias],"raw point-add data-dependent trace"
                else:traces[alias]=trace
        if (i+1)%2000==0:print("add pairs:",i+1,flush=True)
    print("PASS:",len(inputs),"raw point-add pairs;",len(inputs)*3,
          "actual AArch64 raw-add invocations; equality flag, distinct/opposite finite outputs,",
          "aliases, canonical bounds, canaries, stack scratch cleanse, AAPCS64,",96,
          "equal-PC/address trace samples including equality and infinity. No native timing/CT proof.")

def mixed_tests(r,count):
    rng=random.Random(0x4D49585F534D32)
    inputs=[]
    for z in (1,2,3,(1<<32)-1,1<<32,(1<<64)-1,1<<64,P//2,P-2,P-1):
        # Exercise opposite finite points and ordinary distinct-point additions.
        for q in ((G[0],-G[1]%P),add(G,G)):
            inputs.append((mont(G,z),mont(q,1)[:2],add(G,q)))
    p,q=G,add(G,G)
    for i in range(count):
        peer=(p[0],-p[1]%P) if i%4==0 else q
        assert p!=peer
        inputs.append((mont(p,rng.randrange(1,P)),mont(peer,1)[:2],add(p,peer)))
        p=add(p,G)
        q=add(q,add(G,G))
    traces={}
    for i,(a,b,want) in enumerate(inputs):
        for alias in range(3):
            traced=i<32
            got,trace,_=invoke(r,a,alias,traced,b,True)
            assert affine(got)==want,(i,alias,"raw mixed")
            if traced:
                if alias in traces:
                    assert trace==traces[alias],"raw mixed data-dependent trace"
                else:traces[alias]=trace
        if (i+1)%2000==0:print("mixed pairs:",i+1,flush=True)
    print("PASS:",len(inputs),"distinct finite or opposite raw mixed-add pairs;",
          len(inputs)*3,"actual AArch64 mixed-add invocations; aliases, canonical bounds,",
          "canaries, stack scratch cleanse, AAPCS64, 96 equal-PC/address trace samples. No native timing/CT proof.")

def main():
    a=argparse.ArgumentParser()
    a.add_argument("elf",type=Path)
    a.add_argument("--random",type=int,default=10000)
    a.add_argument("--add-only",action="store_true")
    a.add_argument("--mixed-only",action="store_true")
    args=a.parse_args()
    r=Runner(args.elf)
    if args.add_only:
        add_tests(r,args.random)
        return
    if args.mixed_only:
        mixed_tests(r,args.random)
        return
    rng=random.Random(0x534d32454341524d)
    assert (G[1]**2-G[0]**3-A*G[0]-B)%P==0
    inputs=[]
    # Valid point encodings at representative Z values; randomized Z
    # for subsequent changing valid points with alternating Y signs.
    for z in (1,2,3,(1<<32)-1,1<<32,(1<<64)-1,1<<64,P//2,P-2,P-1):
        inputs.extend([(mont(G,z),add(G,G)),
                       (mont((G[0],-G[1]%P),z),add((G[0],-G[1]%P),(G[0],-G[1]%P)))])
    for x,y in [(0,0),(1,1),(0,P-1),(P-1,0),(P-1,P-1)]:
        inputs.append(((x,y,0),None))
    # The BoringSSL infinity conventions may leave arbitrary canonical X/Y.
    p=G
    for i in range(args.random):
        z=rng.randrange(1,P)
        q=p if i%2==0 else (p[0],-p[1]%P)
        inputs.append((mont(q,z),add(q,q)))
        p=add(p,G)
    traces={}
    for i,(pt,want) in enumerate(inputs):
        for alias in (False,True):
            traced=i<32
            got,trace,_=invoke(r,pt,alias,traced)
            if affine(got)!=want:
                raise SystemExit(f"FAIL point double case={i} alias={alias} got={affine(got)} want={want}")
            if traced:
                if alias in traces:
                    assert trace==traces[alias],"different instruction/address trace across inputs"
                else:traces[alias]=trace
        if (i+1)%2000==0:print("points:",i+1,flush=True)
    print("PASS:",len(inputs),"points; total",len(inputs)*2,"actual AArch64"
          " instruction invocations incl aliasing, valid curve/infinity,"
          " canonical bounds, canaries, stack scratch cleanse, AAPCS64 and 64 equal-PC/address trace samples"
          " (32 distinct inputs, two alias modes). No native timing/CT proof.")
if __name__=="__main__":main()
