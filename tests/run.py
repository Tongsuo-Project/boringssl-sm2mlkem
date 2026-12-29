#!/usr/bin/env python3
"""Compare two independently linked SM2 adapters on reproducible test-only scalars."""
import argparse, hashlib, pathlib, random, subprocess, tempfile, time
N = int('FFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFF7203DF6B21C6052B53BBF40939D54123', 16)

def run():
    p = argparse.ArgumentParser()
    p.add_argument('boringssl', type=pathlib.Path)
    p.add_argument('openssl', type=pathlib.Path)
    p.add_argument('--count', type=int, default=10000)
    ns = p.parse_args()
    if ns.count < 1: p.error('--count must be positive')
    r = random.Random(0x534D324D4C4B454D)  # not a production RNG
    cases = [(1,1), (1,N-1), (N-1,N-1), (2,N-2), (1,1<<255)]
    cases += [(r.randrange(1,N), r.randrange(1,N)) for _ in range(ns.count)]
    data=''.join(f'{a:064x} {b:064x}\n' for a,b in cases).encode('ascii')
    print('cases:',len(cases),'random:',ns.count,'input sha256:',hashlib.sha256(data).hexdigest(),flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        paths=[]
        for ex in (ns.boringssl, ns.openssl):
            path=pathlib.Path(tmp)/str(len(paths)); paths.append(path)
            start=time.monotonic()
            with path.open('wb') as f: subprocess.run([str(ex.resolve())],input=data,stdout=f,check=True)
            print(ex, 'seconds:',round(time.monotonic()-start,3),'output sha256:',hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)
        leading_zero=0; total=0
        with paths[0].open('rb') as a, paths[1].open('rb') as b:
            for i in range(len(cases)):
                x,y=a.readline(),b.readline()
                if x!=y or not x: raise SystemExit(f'differential mismatch at case {i}')
                pa,pb,s=x.split()
                if len(pa)!=130 or len(pb)!=130 or len(s)!=64: raise SystemExit('wrong output widths')
                leading_zero += s.startswith(b'00'); total+=1
            if a.readline() or b.readline(): raise SystemExit('unexpected extra output')
        print('PASS:',total,'matched cases; shared secrets with leading zero:',leading_zero)
        if ns.count >= 10000 and leading_zero==0: raise SystemExit('no leading-zero coverage')
if __name__=='__main__': run()
