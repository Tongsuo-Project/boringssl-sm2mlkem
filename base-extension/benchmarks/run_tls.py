#!/usr/bin/env python3
"""Preliminary TLS 1.3 full-handshake benchmark over in-memory BIO pairs."""
import argparse
import csv
import hashlib
import math
import os
from pathlib import Path
import shlex
import statistics
import subprocess
import tempfile
import time
from run import digest, log_cmd


def checked(log, args, cwd=None):
    cp = log_cmd(log, args, cwd)
    if cp.returncode:
        raise SystemExit(cp.returncode)
    return cp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--hrr-samples", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.samples <= 100000 or not 0 <= args.hrr_samples <= 100000:
        parser.error("invalid sample count")
    src, build, out = args.source.resolve(), args.build.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    libs = [build/"libssl.a", build/"libcrypto.a"]
    source = Path(__file__).with_name("tls_handshake_bench.cc").resolve()
    cache = dict(line.split("=", 1) for line in (build/"CMakeCache.txt").read_text().splitlines()
                 if "=" in line and not line.startswith(("//", "#")))
    cxx = cache.get("CMAKE_CXX_COMPILER:FILEPATH", "c++")
    build_type = cache.get("CMAKE_BUILD_TYPE:STRING", "Release").upper()
    flags = shlex.split(cache.get("CMAKE_CXX_FLAGS:STRING", "")) + shlex.split(
        cache.get(f"CMAKE_CXX_FLAGS_{build_type}:STRING", ""))
    raw = out/"raw.csv"
    before = [digest(lib) for lib in libs]
    with tempfile.TemporaryDirectory() as dirstr, (out/"environment.txt").open("w") as log:
        temp = Path(dirstr)
        log.write("PRELIMINARY/NOISY: in-memory BIO pairs; concurrent VM builds; no pinning.\n")
        log.write(f"UTC start: {time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}\n")
        log.write(f"Source: {src}\nBuild: {build}\n")
        for lib, sha in zip(libs, before):
            log.write(f"sha256 {sha} {lib}\n")
        log.write(f"sha256 {digest(source)} {source}\n")
        for command, cwd in ((["uname","-a"],None),(["lscpu"],None),
                             (["git","rev-parse","HEAD"],src),(["git","status","--short"],src),
                             ([cxx,"--version"],None),(["openssl","version"],None)):
            if command[0] == "lscpu":
                if log_cmd(log, command, cwd).returncode:
                    cpuinfo = Path("/proc/cpuinfo")
                    if cpuinfo.exists():
                        log.write("Fallback CPU info:\n" + "\n".join(cpuinfo.read_text().splitlines()[:32]) + "\n")
            else:
                checked(log, command, cwd)
        diff=subprocess.run(["git","diff","--binary","HEAD"],cwd=src,stdout=subprocess.PIPE,check=True)
        log.write("Tracked working diff SHA-256: "+hashlib.sha256(diff.stdout).hexdigest()+"\n")
        for key,val in cache.items():
            if key.startswith(("CMAKE_BUILD_TYPE","CMAKE_CXX_FLAGS","CMAKE_CXX_COMPILER",
                               "OPENSSL_NO_ASM","FIPS")):
                log.write(f"{key}={val}\n")
        if hasattr(os,"sched_getaffinity"):
            log.write(f"Allowed CPUs: {sorted(os.sched_getaffinity(0))}\n")
        # Generate a short-lived, test-only ECDSA CA and leaf; the BoringSSL
        # client validates the chain and hostname. OpenSSL is only the offline
        # cert fixture generator, not linked to the benchmark.
        ca, cakey = temp/"ca.pem",temp/"ca.key"
        leaf, leafkey, csr = temp/"leaf.pem",temp/"leaf.key",temp/"leaf.csr"
        ext = temp/"ext.cnf"
        ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:bench.example\n")
        checked(log, ["openssl","req","-x509","-newkey","ec","-pkeyopt",
                      "ec_paramgen_curve:prime256v1","-noenc","-keyout",str(cakey),
                      "-out",str(ca),"-days","1","-sha256","-subj","/CN=Ephemeral benchmark CA",
                      "-addext","basicConstraints=critical,CA:TRUE",
                      "-addext","keyUsage=critical,keyCertSign,cRLSign"])
        checked(log, ["openssl","req","-new","-newkey","ec","-pkeyopt",
                      "ec_paramgen_curve:prime256v1","-noenc","-keyout",str(leafkey),
                      "-out",str(csr),"-subj","/CN=bench.example"])
        checked(log, ["openssl","x509","-req","-in",str(csr),"-CA",str(ca),
                      "-CAkey",str(cakey),"-CAcreateserial","-days","1","-sha256",
                      "-extfile",str(ext),"-out",str(leaf)])
        exe=temp/"tls_handshake_bench"
        checked(log,[cxx,"-std=c++17",*flags,"-I",str(src/"include"),str(source),
                     *(str(lib) for lib in libs),"-pthread","-o",str(exe)])
        log.write(f"sha256 {digest(exe)} benchmark executable\n")
        log.write(f"sha256 {digest(ca)} public CA certificate\n")
        log.write(f"sha256 {digest(leaf)} public leaf certificate\n")
        command=[str(exe),str(ca),str(leaf),str(leafkey),str(args.samples),str(args.hrr_samples)]
        log.write("+ "+shlex.join(command)+"\n")
        log.flush()
        start=time.monotonic()
        with raw.open("w") as f:
            result=subprocess.run(command,stdout=f,stderr=log,text=True)
        log.write(f"Wall elapsed incl smoke test: {time.monotonic()-start:.6f} s; exit {result.returncode}\n")
        log.write(f"UTC end: {time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}\n")
        after=[digest(lib) for lib in libs]
        log.write("Post-run library SHA-256: "+" ".join(after)+"\n")
        if result.returncode or before!=after:
            raise SystemExit(result.returncode or "Build archives changed; discard run.")
    data={}
    with raw.open() as f:
        for row in csv.DictReader(f):
            data.setdefault((row["scenario"],row["group"]),[]).append(row)
    if len(data)!=(8 if args.hrr_samples else 4):
        raise SystemExit("Missing scenarios")
    lines=[
        "# Preliminary TLS 1.3 full-handshake benchmark", "",
        "**No network latency included. Not a production capacity estimate.**",
        "Both endpoints are in one process connected by BIO pairs. The measured",
        "interval starts after context, SSL, group policy, hostname, and BIO",
        "setup, and ends when both client and server handshakes are complete.",
        "It includes TLS framing, key exchange, ECDSA server authentication,",
        "chain/hostname verification, and Finished processing, but not socket",
        "creation, scheduling of a real network, DNS or application data.", "",
        "TLS_AES_128_GCM_SHA256, fresh handshake only; session cache, ticket issue",
        "and early data disabled. Ephemeral ECDSA P-256 CA/leaf is generated",
        "by OpenSSL as test data; the benchmark links only the patched BoringSSL",
        "static archives. Each sample asserts both peers' TLS version, selected",
        "group, cipher suite, non-resumption, and successful verification.",
        "A wrong-hostname negative check must fail certificate verification.",
        "The normal scenario offers the single configured group's share; the",
        "separate forced-HRR scenario is deliberately artificial (empty",
        "initial key_share). Its RTT implications are not measured here.", "",
        "The measurements are noisy due to concurrent VM builds/tasks. No",
        "cycles, ARM64, network impairment, memory, 0-RTT, or production",
        "verification or throughput numbers are claimed.", "",
        "| Scenario | Group | Samples | Handshake p50 / p95 (µs) | HRR count | CH first / total bytes | SH final / total bytes |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    def value_range(rows, field):
        vv=sorted(set(int(r[field]) for r in rows))
        return str(vv[0]) if vv[0]==vv[-1] else str(vv[0])+"–"+str(vv[-1])
    for (scenario,group),rows in data.items():
        expected=args.samples if scenario=="initial-share" else args.hrr_samples
        if len(rows)!=expected:
            raise SystemExit("Unexpected sample count")
        values=sorted(int(r["handshake_ns"]) for r in rows)
        p50=statistics.median(values)/1000
        p95=values[math.ceil(.95*len(values))-1]/1000
        hrr=sum(int(r["hrr"]) for r in rows)
        ch=" / ".join(value_range(rows,f) for f in ("client_hello_first_bytes","client_hello_total_bytes"))
        sh=" / ".join(value_range(rows,f) for f in ("server_hello_final_bytes","server_hello_total_bytes"))
        lines.append(f"| {scenario} | {group} | {len(rows)} | {p50:.1f} / {p95:.1f} | {hrr} | {ch} | {sh} |")
    lines.extend(["",
                  "CH and SH lengths are actual complete TLS handshake messages,",
                  "including four-byte handshake headers, not TLS records or TCP packets.",
                  "In forced-HRR, totals include both messages. Plain SM2 is not",
                  "registered as a TLS group and so has no full TLS measurement.",
                  "", "Raw observations: [raw.csv](raw.csv).",
                  "CPU, compiler, cert-fixture commands, negative and concurrent smoke",
                  "test outcomes: [environment.txt](environment.txt).", ""])
    (out/"RESULTS.md").write_text("\n".join(lines))


if __name__=="__main__":
    main()
