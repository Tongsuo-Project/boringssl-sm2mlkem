#!/usr/bin/env python3
"""Install the matching native SM2-MLKEM768 patch series on a clean checkout."""
import argparse
import json
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def git(repo, *args, env=None, check=True):
    return subprocess.run(
        ["git", "-C", str(repo), *args], env=env, check=check, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


def ancestor(repo, commit, head):
    return git(repo, "merge-base", "--is-ancestor", commit, head,
               check=False).returncode == 0


def clean_checkout(repo):
    root = pathlib.Path(git(repo, "rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if root != repo:
        raise ValueError(f"Pass the BoringSSL repository root ({root}), not a subdirectory.")
    if git(repo, "status", "--porcelain").stdout:
        raise ValueError("Checkout must be clean (including untracked files).")
    for state in ("rebase-apply", "rebase-merge", "MERGE_HEAD",
                  "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer"):
        path = pathlib.Path(git(repo, "rev-parse", "--git-path", state).stdout.strip())
        if not path.is_absolute():
            path = repo / path
        if path.exists():
            raise ValueError(f"Finish or abort the existing Git operation ({state}) first.")


def select_entry(repo, entries, head, tree):
    # A released final tree is a successful no-op; require its upstream ancestry,
    # not just a matching tree hash from an unrelated repository.
    for entry in entries:
        upstream = entry.get("base") or entry["upstream"]
        if tree == entry["patched_tree"] and ancestor(repo, upstream, head):
            return entry, True
    match = next((e for e in entries if e.get("base") == head), None)
    if match:
        return match, False
    for entry in entries:
        if entry.get("base_tree") == tree and ancestor(repo, entry["upstream"], head):
            return entry, False
    raise ValueError(f"No native patch series for {head}. See manifest.json for supported commits.")


def preflight(repo, patches, expected_tree):
    # Check the complete series with an isolated temporary index and object
    # store, preserving the real index, working tree and commit history.
    with tempfile.TemporaryDirectory() as td:
        temp = pathlib.Path(td)
        objects = temp / "objects"
        objects.mkdir()
        source_objects = pathlib.Path(git(repo, "rev-parse", "--git-path", "objects").stdout.strip())
        if not source_objects.is_absolute():
            source_objects = (repo / source_objects).resolve()
        alternates = str(source_objects)
        if os.environ.get("GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            alternates += os.pathsep + os.environ["GIT_ALTERNATE_OBJECT_DIRECTORIES"]
        env = dict(os.environ, GIT_INDEX_FILE=str(temp / "index"),
                   GIT_OBJECT_DIRECTORY=str(objects), GIT_ALTERNATE_OBJECT_DIRECTORIES=alternates)
        git(repo, "read-tree", "HEAD", env=env)
        for patch in patches:
            git(repo, "apply", "--cached", "--check", str(patch), env=env)
            git(repo, "apply", "--cached", str(patch), env=env)
            print("Preflight OK:", patch.name)
        if git(repo, "write-tree", env=env).stdout.strip() != expected_tree:
            raise ValueError("Preflight tree differs from the released patch tree.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout", type=pathlib.Path, help="Chromium src or BoringSSL checkout root.")
    p.add_argument("--dry-run", action="store_true", help="Validate without modifying the checkout.")
    p.add_argument("--portable", action="store_true",
                   help="Legacy: explicitly install the historical generic-only implementation.")
    args = p.parse_args()
    repo = args.checkout.resolve()
    # Chromium checkout roots contain a DEPS file and a separately checked-out
    # BoringSSL dependency. Only that dependency is changed by this installer.
    embedded = repo / "third_party/boringssl/src"
    if (repo / "DEPS").is_file() and embedded.is_dir():
        repo = embedded.resolve()
        print("Detected Chromium checkout; applying to BoringSSL dependency.")
    try:
        clean_checkout(repo)
        if args.portable:
            print("Legacy generic-only mode; omit --portable for automatic native selection.")
            cmd = ["python3", str(ROOT / "base-extension/scripts/apply_patch.py"), str(repo)]
            if args.dry_run:
                cmd.append("--dry-run")
            subprocess.run(cmd, check=True)
            return
        head = git(repo, "rev-parse", "HEAD").stdout.strip()
        tree = git(repo, "rev-parse", "HEAD^{tree}").stdout.strip()
        manifest = json.loads((ROOT / "manifest.json").read_text())
        entry, already = select_entry(repo, manifest["optimized"], head, tree)
        if git(repo, "grep", "-q", "MLKEM768_generate_key", "--",
               "include/openssl/mlkem.h", check=False).returncode != 0:
            raise ValueError("Required existing ML-KEM-768 API is missing.")
        installed = git(repo, "grep", "-q", "curveSM2MLKEM768", "--", "ssl",
                        "include/openssl", check=False).returncode == 0
        if already:
            if not installed:
                raise ValueError("Released tree has no expected SM2-MLKEM group.")
            print("Already installed:", entry["name"], tree)
            return
        if installed != bool(entry.get("base_tree")):
            raise ValueError("Unexpected presence/absence of the SM2/TLS implementation.")
        patches = [(ROOT / name).resolve() for name in entry["patches"]]
        if not patches or any(not x.is_file() or ROOT not in x.parents for x in patches):
            raise ValueError("Incomplete native patch series.")
        print("Matched:", entry["name"], head)
        preflight(repo, patches, entry["patched_tree"])
        if args.dry_run:
            print("Dry-run only: no files or commits changed.")
            return
        # Do not modify a checkout that changed while preflight was running.
        clean_checkout(repo)
        if git(repo, "rev-parse", "HEAD").stdout.strip() != head:
            raise ValueError("Checkout changed during preflight; refusing to apply.")
        result = git(repo, "am", *map(str, patches), check=False)
        print(result.stdout, end="")
        if result.returncode:
            print(result.stderr, end="")
            git(repo, "am", "--abort", check=False)
            raise ValueError("Patch application failed; inspect checkout after abort.")
        if git(repo, "rev-parse", "HEAD^{tree}").stdout.strip() != entry["patched_tree"]:
            raise ValueError("Applied tree differs from expected release; do not build or deploy.")
        print("Applied:", entry["name"], git(repo, "rev-parse", "HEAD").stdout.strip())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as e:
        if isinstance(e, subprocess.CalledProcessError):
            print((e.stderr or "").strip())
        p.exit(1, f"ERROR: {e}\n")


if __name__ == "__main__":
    main()
