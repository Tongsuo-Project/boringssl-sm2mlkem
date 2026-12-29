#!/usr/bin/env python3
"""Run honest full TLS1.3 4590 loopback interop; local test certs only."""
import argparse, pathlib, socket, subprocess, tempfile, time
G='curveSM2MLKEM768'
REQ=b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n'

def port():
    with socket.socket() as s: s.bind(('127.0.0.1',0)); return s.getsockname()[1]

def run_pair(bssl, other, name, server_is_bssl, cert, key, logs):
    p=port(); f=logs/f'{name}.server.log'; c=logs/f'{name}.client.log'
    if server_is_bssl:
        server=[bssl,'server',str(p),cert,key]
        if other==bssl: client=[bssl,'client',str(p),cert,key]
        else: client=[other,'s_client','-connect',f'127.0.0.1:{p}','-servername','localhost','-verify_hostname','localhost','-CAfile',cert,'-verify_return_error','-groups',G,'-tls1_3','-ign_eof']
    else:
        server=[other,'s_server','-accept',f'127.0.0.1:{p}','-cert',cert,'-key',key,'-groups',G,'-tls1_3','-www','-naccept','1']
        client=[bssl,'client',str(p),cert,key]
    print('SERVER',name,' '.join(map(str,server)),flush=True)
    print('CLIENT',name,' '.join(map(str,client)),flush=True)
    with f.open('wb') as sf:
        proc=subprocess.Popen(list(map(str,server)),stdout=sf,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            for _ in range(80):
                if proc.poll() is not None: raise RuntimeError('server terminated before client')
                if server_is_bssl and b'READY' in f.read_bytes(): break
                if not server_is_bssl and b'ACCEPT' in f.read_bytes(): break
                time.sleep(.05)
            else: raise RuntimeError('server readiness not observed')
            with c.open('wb') as cf:
                cp=subprocess.run(list(map(str,client)),input=REQ,stdout=cf,stderr=subprocess.STDOUT,timeout=15)
            sr=proc.wait(timeout=10); cr=cp.returncode
            bl=(f if server_is_bssl else c).read_text(errors='replace')
            if sr or cr or 'NEGOTIATED_GROUP=4590 NAME=curveSM2MLKEM768 VERSION=0304 RESUMED=0' not in bl or 'HTTP_OK' not in bl:
                raise RuntimeError(f'{name}: failed (server {sr}, client {cr})')
            if other!=bssl and server_is_bssl:
                output=c.read_text(errors='replace')
                if 'HTTP/1.0 200 OK' not in output: raise RuntimeError('peer HTTP response absent')
            if other==bssl:
                output=c.read_text(errors='replace')
                if 'NEGOTIATED_GROUP=4590 ' not in output or 'HTTP_OK' not in output: raise RuntimeError('client did not confirm 4590')
            print('PASS',name,flush=True)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=2)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('boringssl_peer',type=pathlib.Path);p.add_argument('--peer',action='append',default=[],type=pathlib.Path);p.add_argument('--logs',required=True,type=pathlib.Path);ns=p.parse_args()
    logs=ns.logs.resolve(); logs.mkdir(parents=True,exist_ok=True); bssl=ns.boringssl_peer.resolve()
    with tempfile.TemporaryDirectory() as td:
        for alg in ('rsa','ecdsa'):
            cert=pathlib.Path(td)/f'{alg}.pem'; key=pathlib.Path(td)/f'{alg}.key'
            opts=['-newkey','rsa:2048'] if alg=='rsa' else ['-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256']
            subprocess.run(['openssl','req','-x509',*opts,'-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
            run_pair(bssl,bssl,f'{alg}-boringssl-boringssl',True,cert,key,logs)
            for index,peer in enumerate(ns.peer):
                peer=peer.resolve()
                run_pair(bssl,peer,f'{alg}-peer{index}-client',True,cert,key,logs)
                run_pair(bssl,peer,f'{alg}-peer{index}-server',False,cert,key,logs)
if __name__=='__main__':main()
