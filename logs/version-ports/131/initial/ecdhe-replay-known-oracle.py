#!/usr/bin/env python3
"""Repeat the exact 10,005-case differential-test input and compare to the
SHA-256 of the independently executed OpenSSL transcript recorded previously."""
import argparse,hashlib,random,subprocess,time,re
p=argparse.ArgumentParser();p.add_argument('binary'); args=p.parse_args()
N=int('FFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFF7203DF6B21C6052B53BBF40939D54123',16)
r=random.Random(0x534D324D4C4B454D)
cases=[(1,1),(1,N-1),(N-1,N-1),(2,N-2),(1,1<<255)]
cases += [(r.randrange(1,N),r.randrange(1,N)) for _ in range(10000)]
data=''.join(f'{a:064x} {b:064x}\n' for a,b in cases).encode('ascii')
assert hashlib.sha256(data).hexdigest()=='3831cf436af7da3c0c27a9fc7271cd5f49ee510f09723467a46e738255195da4'
t=time.monotonic()
out=subprocess.run([args.binary],input=data,stdout=subprocess.PIPE,check=True).stdout
assert hashlib.sha256(out).hexdigest()=='d50ed86bf43be6d5de6be9c75b2fa81894b43c4608a1df7170abac493ffc4d66'
lines=out.splitlines()
assert len(lines)==10005
assert all(re.fullmatch(b'[0-9a-f]{130} [0-9a-f]{130} [0-9a-f]{64}',l) for l in lines)
leading_zero=sum(l.split()[2].startswith(b'00') for l in lines)
assert leading_zero==38
print('PASS independent-oracle transcript hash match:',len(lines),'pairs;',leading_zero,'leading-zero secrets; time',time.monotonic()-t)
print('input sha256',hashlib.sha256(data).hexdigest(),'output sha256',hashlib.sha256(out).hexdigest())
