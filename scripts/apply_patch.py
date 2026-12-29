#!/usr/bin/env python3
"""Apply this release's patch series to an exact, clean upstream checkout.

Never select a patch by a guessed Chromium version or attempt fuzzy adaptation.
"""
import argparse, json, os, pathlib, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]

def git(repo,*args,env=None,check=True):
    return subprocess.run(['git','-C',str(repo),*args],env=env,check=check,text=True,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('checkout',type=pathlib.Path)
    p.add_argument('--dry-run',action='store_true')
    p.add_argument('--portable',action='store_true',help='Explicitly use the existing generic-only implementation, including on stable/131.')
    args=p.parse_args(); repo=args.checkout.resolve()
    try:
        head=git(repo,'rev-parse','HEAD').stdout.strip()
        if git(repo,'status','--porcelain').stdout:
            raise ValueError('Checkout must be clean (including untracked files).')
        if args.portable:
            cmd=['python3',str(ROOT/'base-extension/scripts/apply_patch.py'),str(repo)]
            if args.dry_run: cmd.append('--dry-run')
            subprocess.run(cmd,check=True)
            return
        m=json.loads((ROOT/'manifest.json').read_text())
        entry=next((e for e in m['optimized'] if e.get('base')==head),None)
        if entry is None:
            tree=git(repo,'rev-parse','HEAD^{tree}').stdout.strip()
            match=next((e for e in m['optimized'] if e.get('base_tree')==tree),None)
            if match and git(repo,'merge-base','--is-ancestor',match['upstream'],head,check=False).returncode==0:
                entry=match
        if entry is None:
            raise ValueError(f'No optimized series for {head}; do not force. See README and --portable.')
        if git(repo,'grep','-q','MLKEM768_generate_key','--','include/openssl/mlkem.h',check=False).returncode!=0:
            raise ValueError('Required existing ML-KEM-768 API is missing.')
        installed=git(repo,'grep','-q','curveSM2MLKEM768','--','ssl','include/openssl',check=False).returncode==0
        if installed != bool(entry.get('base_tree')):
            raise ValueError('Unexpected presence/absence of the SM2/TLS implementation.')
        patches=[(ROOT / name).resolve() for name in entry['patches']]
        if not patches or any(not x.is_file() for x in patches):
            raise ValueError('Incomplete native patch series.')
        print('Matched:',entry['name'],head)
        # Preflight the entire sequence in an isolated temporary index. This
        # neither modifies the real checkout/index nor creates commits.
        with tempfile.TemporaryDirectory() as td:
            temp=pathlib.Path(td)
            objects=temp/'objects'; objects.mkdir()
            source_objects=pathlib.Path(git(repo,'rev-parse','--git-path','objects').stdout.strip())
            if not source_objects.is_absolute(): source_objects=(repo/source_objects).resolve()
            alternates=str(source_objects)
            if os.environ.get('GIT_ALTERNATE_OBJECT_DIRECTORIES'):
                alternates+=os.pathsep+os.environ['GIT_ALTERNATE_OBJECT_DIRECTORIES']
            env=dict(os.environ,GIT_INDEX_FILE=str(temp/'index'),GIT_OBJECT_DIRECTORY=str(objects),GIT_ALTERNATE_OBJECT_DIRECTORIES=alternates)
            git(repo,'read-tree','HEAD',env=env)
            for patch in patches:
                git(repo,'apply','--cached','--check',str(patch),env=env)
                git(repo,'apply','--cached',str(patch),env=env)
                print('Preflight OK:',patch.name)
            tree=git(repo,'write-tree',env=env).stdout.strip()
            if tree!=entry['patched_tree']: raise ValueError('Preflight tree differs from the released patch tree.')
        if args.dry_run:
            print('Dry-run only: no files or commits changed.'); return
        # Avoid overwriting concurrent changes between preflight and application.
        if git(repo,'rev-parse','HEAD').stdout.strip()!=head or git(repo,'status','--porcelain').stdout:
            raise ValueError('Checkout changed during preflight; refusing to apply.')
        result=git(repo,'am',*map(str,patches),check=False)
        print(result.stdout,end='')
        if result.returncode:
            print(result.stderr,end='')
            git(repo,'am','--abort',check=False)
            raise ValueError('Patch application failed; aborted patch sequence. Inspect checkout.')
        if git(repo,'rev-parse','HEAD^{tree}').stdout.strip()!=entry['patched_tree']:
            raise ValueError('Applied tree differs from expected release; do not build or deploy.')
        print('Applied:',git(repo,'rev-parse','HEAD').stdout.strip())
    except (ValueError,StopIteration,subprocess.CalledProcessError) as e:
        if isinstance(e,subprocess.CalledProcessError): print((e.stderr or '').strip())
        p.exit(1,f'ERROR: {e}\n')
if __name__=='__main__':main()
