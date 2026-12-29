#!/usr/bin/env python3
"""Build and run the test-only key-share microbenchmark against CMake archives."""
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


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def log_cmd(log, args, cwd=None):
    log.write("+ " + shlex.join(str(x) for x in args) + "\n")
    log.flush()
    cp = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True)
    log.write(cp.stdout + f"\n(exit {cp.returncode})\n")
    log.flush()
    return cp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=200)
    args = parser.parse_args()
    if not (1 <= args.samples <= 100000):
        parser.error("samples must be in [1,100000]")
    src, build, out = args.source.resolve(), args.build.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    libs = [build / "libssl.a", build / "libcrypto.a"]
    for lib in libs:
        if not lib.is_file():
            parser.error(f"archive missing: {lib}")
    cache = build / "CMakeCache.txt"
    cache_text = cache.read_text()
    entries = dict(line.split("=", 1) for line in cache_text.splitlines()
                   if "=" in line and not line.startswith(("//", "#")))
    cxx = entries.get("CMAKE_CXX_COMPILER:FILEPATH", "c++")
    build_type = entries.get("CMAKE_BUILD_TYPE:STRING", "Release").upper()
    flags = shlex.split(entries.get("CMAKE_CXX_FLAGS:STRING", ""))
    flags += shlex.split(entries.get(f"CMAKE_CXX_FLAGS_{build_type}:STRING", ""))
    source = Path(__file__).with_name("keyshare_bench.cc").resolve()
    raw = out / "raw.csv"
    with (out / "environment.txt").open("w") as log, tempfile.TemporaryDirectory() as temp:
        log.write("PRELIMINARY/NOISY: concurrent builds and tasks may affect measurements.\n")
        log.write(f"UTC start: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
        log.write(f"Source: {src}\nBuild: {build}\n")
        log.write("No CPU affinity enforcement or frequency stabilization.\n")
        log.write("Samples per group: " + str(args.samples) + "; warmup rounds: 10\n")
        pre_hash = [digest(lib) for lib in libs]
        for lib, sha in zip(libs, pre_hash):
            log.write(f"sha256 {sha} {lib}\n")
        log.write(f"sha256 {digest(source)} {source}\n")
        for command, cwd in ((["uname", "-a"], None), (["lscpu"], None),
                             (["git", "rev-parse", "HEAD"], src),
                             (["git", "status", "--short"], src),
                             ([cxx, "--version"], None)):
            try:
                log_cmd(log, command, cwd)
            except FileNotFoundError:
                log.write(f"Unavailable: {command[0]}\n")
        diff = subprocess.run(["git", "diff", "--binary", "HEAD"], cwd=src,
                              stdout=subprocess.PIPE, check=True)
        log.write("Git tracked worktree diff SHA-256: " +
                  hashlib.sha256(diff.stdout).hexdigest() + "\n")
        log.write("Relevant CMake configuration:\n")
        for k, v in entries.items():
            if k.startswith(("CMAKE_BUILD_TYPE", "CMAKE_CXX_FLAGS",
                             "CMAKE_CXX_COMPILER", "OPENSSL_NO_ASM", "FIPS")):
                log.write(f"{k}={v}\n")
        if hasattr(os, "sched_getaffinity"):
            log.write(f"Allowed CPU set: {sorted(os.sched_getaffinity(0))}\n")
        exe = Path(temp) / "keyshare_bench"
        compile_command = [cxx, "-std=c++17", *flags, "-I", str(src),
                           "-I", str(src / "include"), str(source),
                           *(str(lib) for lib in libs), "-pthread", "-o", str(exe)]
        result = log_cmd(log, compile_command)
        if result.returncode:
            raise SystemExit(result.returncode)
        log.write(f"sha256 {digest(exe)} benchmark executable\n")
        command = [str(exe), str(args.samples)]
        log.write("+ " + shlex.join(command) + "\n")
        log.flush()
        start = time.monotonic()
        with raw.open("w") as f:
            result = subprocess.run(command, stdout=f, stderr=log, text=True)
        log.write(f"Wall elapsed: {time.monotonic()-start:.6f} s; exit {result.returncode}\n")
        log.write(f"UTC end: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
        if result.returncode:
            raise SystemExit(result.returncode)
        post_hash = [digest(lib) for lib in libs]
        log.write("Post-run archives SHA-256: " + " ".join(post_hash) + "\n")
        if post_hash != pre_hash:
            raise SystemExit("Build archives changed during benchmark; discard this run.")

    data = {}
    with raw.open() as f:
        for row in csv.DictReader(f):
            data.setdefault(row["group"], []).append(row)
    if len(data) != 5 or any(len(rows) != args.samples for rows in data.values()):
        raise SystemExit("Bad row count")
    lines = [
        "# Preliminary key-share microbenchmark",
        "",
        "**Not a production acceptance benchmark.** This is a local,",
        "single-process wall-clock microbenchmark, run while other project",
        "builds/tasks may have been active. No CPU cycle measurements, ARM64,",
        "TLS handshake/throughput, whole ClientHello/ServerHello, memory,",
        "network impairments, or HRR statistics are claimed.",
        "",
        f"Each operation has {args.samples} measured samples per group, after",
        "ten complete rotating-order warmup rounds. Generate and Encap",
        "include fresh object construction, CBB allocation, and share serialization;",
        "Decap uses the generated client state. Destruction and a 32/64-byte",
        "secret-equality check occur outside the timed intervals. SM2-plain-direct",
        "uses standard EC APIs against the internal fixed SM2 group; the other four",
        "rows use BoringSSL's TLS key-share factory. Times are in µs.",
        "",
        "| Group | Generate p50 / p95 | Encap p50 / p95 | Decap p50 / p95 | Client / server share bytes |",
        "|---|---:|---:|---:|---:|",
    ]
    for group, rows in data.items():
        measures = []
        for field in ("generate_ns", "encap_ns", "decap_ns"):
            values = sorted(int(r[field]) for r in rows)
            med = statistics.median(values) / 1000
            p95 = values[math.ceil(.95 * len(values)) - 1] / 1000
            measures.append(f"{med:.3f} / {p95:.3f}")
        lengths = {(r["client_share_bytes"], r["server_share_bytes"]) for r in rows}
        if len(lengths) != 1:
            raise SystemExit("Inconsistent share lengths")
        c, s = next(iter(lengths))
        lines.append(f"| {group} | {' | '.join(measures)} | {c} / {s} |")
    lines.extend(["", "Raw samples: [raw.csv](raw.csv).",
                  "Build, CPU, compiler and command evidence: [environment.txt](environment.txt).",
                  "", "Share sizes exclude TLS framing, other extensions, certificate messages",
                  "and transport records. The 33-byte differential between the hybrids follows",
                  "their uncompressed SM2 vs X25519 share encodings; it is not a measurement",
                  "of the entire ClientHello or ServerHello.", ""])
    (out / "RESULTS.md").write_text("\n".join(lines))

if __name__ == "__main__":
    main()
