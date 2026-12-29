#!/usr/bin/env python3
"""Build and test explicit already-patched local BoringSSL checkouts.

Set PATH to a supported CMake/Ninja/Go toolchain. Exits nonzero on any failure;
no skipped check is represented as a pass. Use --full for full runner/gtest.
"""
import argparse, json, pathlib, re, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]

def run(cmd,cwd,log):
    line='+ '+ ' '.join(map(str,cmd))
    print(line,flush=True); log.write(line+'\n'); log.flush()
    subprocess.run([str(s) for s in cmd],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,check=True)

def run_gtest(cmd,cwd,log):
    line='+ '+ ' '.join(map(str,cmd)); print(line,flush=True); log.write(line+'\n'); log.flush()
    r=subprocess.run([str(s) for s in cmd],cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log.write(r.stdout); log.flush()
    if r.returncode: raise subprocess.CalledProcessError(r.returncode,cmd)
    match=re.search(r'Running (\d+) tests? from',r.stdout)
    if not match or int(match.group(1))==0: raise RuntimeError('No gtest cases actually ran')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('checkouts',nargs='+',type=pathlib.Path)
    p.add_argument('--build-root',required=True,type=pathlib.Path)
    p.add_argument('--jobs',type=int,default=4); p.add_argument('--full',action='store_true')
    args=p.parse_args(); buildroot=args.build_root.resolve(); buildroot.mkdir(parents=True,exist_ok=True)
    m=json.loads((ROOT/'manifest.json').read_text()); failed=[]
    for repo in args.checkouts:
        repo=repo.resolve(); matches=[]
        for e in m['boringssl']:
            if subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',e['base'],'HEAD'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
                matches.append(e)
        if len(matches)!=1: p.exit(1,f'{repo}: unknown or ambiguous ancestry\n')
        e=matches[0]
        if len(e['patches'])!=2: p.exit(1,f'{repo}: only incomplete curve-only adapter available\n')
        if subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD^{tree}'],text=True).strip()!=e['patched_tree'] or subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],text=True).strip():
            p.exit(1,f'{repo}: expected an exact clean patched tree\n')
        build=buildroot/e['name']; build.mkdir(exist_ok=True)
        try:
            with (build/'commands.log').open('w') as log:
                run(['git','rev-parse','HEAD'],repo,log)
                run(['git','diff','--check'],repo,log)
                run([sys.executable,'crypto/fipsmodule/ec/generate_sm2_curve_constants.py','--check'],repo,log)
                run(['cmake','-S',repo,'-B',build,'-GNinja','-DCMAKE_BUILD_TYPE=Release','-DBUILD_TESTING=ON'],repo,log)
                targets=['crypto_test','ssl_test','bssl_shim','bssl']+(['handshaker'] if args.full else [])
                run(['cmake','--build',build,'--target',*targets,'-j',args.jobs],repo,log)
                def binary(name):
                    candidates=[f for f in build.rglob(name) if f.is_file() and f.stat().st_mode&0o111]
                    if len(candidates)!=1: raise RuntimeError(f'Expected exactly one executable {name}, found {candidates}')
                    return candidates[0]
                run_gtest([binary('crypto_test')]+([] if args.full else ['--gtest_filter=ECTest.SM2*']),repo,log)
                run_gtest([binary('ssl_test')]+([] if args.full else ['--gtest_filter=SSLTest.SM2MLKEM768*']),repo,log)
                run(['go','test','-count=1','-shim-path',binary('bssl_shim')]+(['-handshaker-path',binary('handshaker')] if args.full else ['-test','SM2MLKEM768*']),repo/'ssl/test/runner',log)
            print(e['name'],'PASS')
        except (subprocess.CalledProcessError,RuntimeError,OSError) as ex:
            failed.append(e['name']); print(e['name'],'FAIL; see',build/'commands.log',ex)
    return int(bool(failed))
if __name__=='__main__': raise SystemExit(main())
