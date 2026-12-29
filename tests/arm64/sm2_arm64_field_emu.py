#!/usr/bin/env python3
"""Functional instruction-emulation test. Not a native ARM64 benchmark or CT proof.
Requires Unicorn 2.1.4 and pyelftools 0.32. Input: linked static AArch64 ELF
that exports sm2_arm64_{mul,sqr,add,sub}; tests whichever expected symbols exist.
"""
import argparse, random, struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_ALL
from unicorn import arm64_const as R

P=int('FFFFFFFEFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF00000000FFFFFFFFFFFFFFFF',16)
RADIX=1<<256
RINV=pow(RADIX,-1,P)
PAGE=4096
STACK=0x700000000
TEST=0x710000000
SENTINEL=0x720000000
SP=STACK+0x8000

class Runner:
    def __init__(self,path):
        self.uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        self.syms={}
        pages=set()
        with open(path,'rb') as f:
            elf=ELFFile(f)
            assert elf['e_machine']=='EM_AARCH64'
            for seg in elf.iter_segments():
                if seg['p_type']!='PT_LOAD':continue
                a=seg['p_vaddr']; e=a+seg['p_memsz']
                for q in range(a//PAGE*PAGE,(e+PAGE-1)//PAGE*PAGE,PAGE):
                    if q not in pages:self.uc.mem_map(q,PAGE,UC_PROT_ALL);pages.add(q)
                data=seg.data()
                if data:self.uc.mem_write(a,data)
            for sec in elf.iter_sections():
                if sec['sh_type']!='SHT_SYMTAB':continue
                for sym in sec.iter_symbols():
                    if sym.name and sym['st_shndx']!='SHN_UNDEF':
                        self.syms[sym.name]=sym['st_value']
        self.uc.mem_map(STACK,0x10000,UC_PROT_ALL)
        self.uc.mem_map(TEST,PAGE,UC_PROT_ALL)
        self.uc.mem_map(SENTINEL,PAGE,UC_PROT_ALL)
        self.regs=[getattr(R,f'UC_ARM64_REG_X{i}') for i in range(19,30)]
        self.regvals=[(0x123456789ab00000+i*0x10234567812345) & ((1<<64)-1) for i in range(11)]
        self.dregs=[getattr(R,f'UC_ARM64_REG_D{i}') for i in range(8,16)]
        self.dvals=[0x4455667788990000+i for i in range(8)]
    def invoke(self, name,a,b,alias):
        if name not in self.syms:raise KeyError(name)
        ap,bp,op=TEST+0x100,TEST+0x200,TEST+0x300
        if alias==1:op=ap
        if alias==2:op=bp
        initial=bytearray(b'\xa5'*PAGE)
        initial[0x100:0x120]=a.to_bytes(32,'little')
        initial[0x200:0x220]=b.to_bytes(32,'little')
        self.uc.mem_write(TEST,bytes(initial))
        self.uc.reg_write(R.UC_ARM64_REG_X0,op)
        self.uc.reg_write(R.UC_ARM64_REG_X1,ap)
        self.uc.reg_write(R.UC_ARM64_REG_X2,bp)
        self.uc.reg_write(R.UC_ARM64_REG_SP,SP)
        self.uc.reg_write(R.UC_ARM64_REG_LR,SENTINEL)
        for reg,v in zip(self.regs,self.regvals):self.uc.reg_write(reg,v)
        for reg,v in zip(self.dregs,self.dvals):self.uc.reg_write(reg,v)
        self.uc.emu_start(self.syms[name],SENTINEL,count=15000)
        assert self.uc.reg_read(R.UC_ARM64_REG_PC)==SENTINEL, ('return',name)
        assert self.uc.reg_read(R.UC_ARM64_REG_SP)==SP, ('stack',name)
        assert all(self.uc.reg_read(reg)==v for reg,v in zip(self.regs,self.regvals)),('callee saves',name)
        assert all(self.uc.reg_read(reg)==v for reg,v in zip(self.dregs,self.dvals)),('vector saves',name)
        data=bytes(self.uc.mem_read(TEST,PAGE))
        i=op-TEST
        assert data[:i]==initial[:i] and data[i+32:]==initial[i+32:],('out-of-range write',name)
        return int.from_bytes(data[i:i+32],'little')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('elf',type=Path)
    ap.add_argument('--random',type=int,default=10000)
    args=ap.parse_args()
    e=Runner(args.elf)
    funcs=[('sm2_arm64_mul',lambda a,b:a*b*RINV%P,(0,1,2)),
           ('sm2_arm64_sqr',lambda a,b:a*a*RINV%P,(0,1)),
           ('sm2_arm64_add',lambda a,b:(a+b)%P,(0,1,2)),
           ('sm2_arm64_sub',lambda a,b:(a-b)%P,(0,1,2))]
    funcs=[x for x in funcs if x[0] in e.syms]
    if not {'sm2_arm64_mul','sm2_arm64_sqr'}.issubset(e.syms):raise SystemExit('required symbols missing')
    edges=[0,1,2,3,(1<<32)-1,1<<32,(1<<64)-1,1<<64,(1<<128)-1,1<<128,P//2,P-3,P-2,P-1]
    rng=random.Random(0x534d3241524d3634)
    cases=[(a,b) for a in edges for b in edges]+[(rng.randrange(P),rng.randrange(P)) for _ in range(args.random)]
    counts={name:0 for name,_,_ in funcs}
    for i,(a,b) in enumerate(cases):
        for name,ref,aliases in funcs:
            want=ref(a,b)
            for alias in aliases:
                got=e.invoke(name,a,b,alias)
                if got!=want:raise SystemExit(f'FAIL {name} case={i} alias={alias} a={a:x} b={b:x} got={got:x} want={want:x}')
                counts[name]+=1
        if (i+1)%2000==0:print('pairs:',i+1,flush=True)
    print('PASS:',len(cases),'pairs:',counts, 'TOTAL',sum(counts.values()),'actual AArch64 instruction emulation; includes bounds, alias, canary, AAPCS64 callee-save checks. No native timing.')
if __name__=='__main__':main()
