#!/usr/bin/env python3
"""Local loopback mutual TLS and exact TLS 1.3 cipher suite interoperability.

Temporary CA, leaf keys and certificates are deleted. External peers enforce
single-suite offers; the BoringSSL peer asserts group, suite, authenticated
peer certificate and non-resumption. This harness is not a production server.
"""
import argparse
import pathlib
import socket
import subprocess
import tempfile
import time

GROUP = "curveSM2MLKEM768"
SUITES = ("TLS_AES_128_GCM_SHA256", "TLS_AES_256_GCM_SHA384",
          "TLS_CHACHA20_POLY1305_SHA256")
REQ = b"GET / HTTP/1.0\r\nHost: localhost\r\n\r\n"


def certs(directory, log):
    p = {k: str(directory / k) for k in ("ca.pem", "ca.key", "server.pem",
                                            "server.key", "client.pem", "client.key")}
    def command(*argv):
        print("CERT CMD", " ".join(argv), flush=True)
        subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, check=True)
    command("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-days", "1", "-subj", "/CN=4590 mTLS test CA",
            "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-keyout", p["ca.key"], "-out", p["ca.pem"])
    for leaf, cn, usage, serial in (("server", "localhost", "serverAuth", "1"),
                                    ("client", "4590-test-client", "clientAuth", "2")):
        csr = str(directory / (leaf + ".csr"))
        ext = directory / (leaf + ".ext")
        ext.write_text("basicConstraints=critical,CA:FALSE\n"
                       "keyUsage=critical,digitalSignature\n"
                       f"extendedKeyUsage={usage}\n"
                       + ("subjectAltName=DNS:localhost\n" if leaf == "server" else ""))
        command("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes",
                "-subj", "/CN=" + cn, "-keyout", p[leaf + ".key"], "-out", csr)
        command("openssl", "x509", "-req", "-in", csr, "-CA", p["ca.pem"],
                "-CAkey", p["ca.key"], "-set_serial", serial, "-days", "1",
                "-extfile", str(ext), "-out", p[leaf + ".pem"])
    return p


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pair(bssl, other, direction, suite, p, logs, name):
    port = free_port()
    addr = f"127.0.0.1:{port}"
    def local(role):
        expected = "client" if role == "server" else "server"
        return [bssl, role, str(port), p["ca.pem"], p[role + ".pem"],
                p[role + ".key"], p[expected + ".pem"], suite]
    def external_credentials(role):
        return ["-cert", p[role + ".pem"], "-key", p[role + ".key"],
                "-CAfile", p["ca.pem"], "-verify_return_error",
                "-groups", GROUP, "-tls1_3", "-ciphersuites", suite]
    if direction == "bssl-server":
        server = local("server")
        client = [other, "s_client", "-connect", addr, "-servername", "localhost",
                  "-verify_hostname", "localhost", "-verify", "2",
                  "-brief", "-ign_eof", *external_credentials("client")]
    else:
        server = [other, "s_server", "-accept", addr, "-Verify", "2",
                  "-www", "-naccept", "1", *external_credentials("server")]
        client = local("client")
    sf, cf = logs / (name + ".server.log"), logs / (name + ".client.log")
    print("SERVER", name, " ".join(server), flush=True)
    print("CLIENT", name, " ".join(client), flush=True)
    with sf.open("wb") as out:
        proc = subprocess.Popen(server, stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL)
        try:
            expected = b"READY" if direction == "bssl-server" else b"ACCEPT"
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("server terminated before client")
                if expected in sf.read_bytes():
                    break
                time.sleep(.05)
            else:
                raise RuntimeError("server readiness not observed")
            with cf.open("wb") as outc:
                cp = subprocess.run(client, input=REQ, stdout=outc,
                                    stderr=subprocess.STDOUT, timeout=15)
            sr = proc.wait(timeout=10)
            if sr or cp.returncode:
                raise RuntimeError(f"server={sr} client={cp.returncode}")
            bssl_log = (sf if direction == "bssl-server" else cf).read_text(errors="replace")
            ext_log = (cf if direction == "bssl-server" else sf).read_text(errors="replace")
            expected = ("NEGOTIATED_GROUP=4590 NAME=curveSM2MLKEM768 VERSION=0304 "
                        f"RESUMED=0 SUITE={suite} PEER_VERIFIED=1 EXPECTED_CERT=1")
            if expected not in bssl_log or "HTTP_OK" not in bssl_log:
                raise RuntimeError("BoringSSL negotiation/auth/application assertions absent")
            if direction == "bssl-server":
                if ("HTTP/1.0 200 OK" not in ext_log or
                        "Verification: OK" not in ext_log or suite not in ext_log):
                    raise RuntimeError("external client verification/suite/HTTP assertions absent")
            elif "CN=4590-test-client" not in ext_log.replace(" ", ""):
                raise RuntimeError("external server client verification not observed")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    print("PASS", name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boringssl_peer", type=pathlib.Path)
    parser.add_argument("--peer", type=pathlib.Path, action="append", required=True)
    parser.add_argument("--logs", type=pathlib.Path, required=True)
    args = parser.parse_args()
    args.logs.mkdir(exist_ok=False, parents=True)
    bssl = str(args.boringssl_peer.resolve())
    failures = []
    total = 0
    with tempfile.TemporaryDirectory(prefix="sm2mlkem-mtls-") as td:
        with (args.logs / "certificate_generation.log").open("wb") as log:
            p = certs(pathlib.Path(td), log)
        for i, path in enumerate(args.peer):
            other = str(path.resolve())
            print("PEER", i, subprocess.check_output([other, "version"], text=True).strip(), flush=True)
            for direction in ("bssl-server", "bssl-client"):
                for suite in SUITES:
                    name = f"peer{i}-{direction}-{suite}"
                    total += 1
                    try:
                        pair(bssl, other, direction, suite, p, args.logs, name)
                    except (RuntimeError, subprocess.SubprocessError) as e:
                        failures.append(name)
                        print("FAIL", name, str(e), flush=True)
    print(f"RESULT {total-len(failures)}/{total} passed; failures={failures}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
