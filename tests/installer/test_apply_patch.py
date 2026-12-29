"""Exercise the installer without an upstream checkout (real Git repositories)."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = pathlib.Path(self.temp.name)
        self.repo = root / "repo"
        self.package = root / "package"
        (self.package / "scripts").mkdir(parents=True)
        (self.package / "patches").mkdir()
        shutil.copyfile(ROOT / "scripts/apply_patch.py", self.package / "scripts/apply_patch.py")
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Installer test")
        self.git("config", "user.email", "installer-test@example.invalid")
        (self.repo / "include/openssl").mkdir(parents=True)
        (self.repo / "include/openssl/mlkem.h").write_text("MLKEM768_generate_key\n")
        self.commit("upstream")
        self.upstream = self.head()
        (self.repo / "ssl").mkdir()
        (self.repo / "ssl/test.cc").write_text("curveSM2MLKEM768\n")
        self.commit("generic")
        self.generic = self.head()
        generic_tree = self.tree()
        self.patch("generic.patch")
        (self.repo / "native.txt").write_text("native\n")
        self.commit("native")
        self.expected = self.tree()
        self.patch("native.patch")
        manifest = {"optimized": [
            {"name": "full", "base": self.upstream, "patched_tree": self.expected,
             "patches": ["patches/generic.patch", "patches/native.patch"]},
            {"name": "upgrade", "upstream": self.upstream, "base_tree": generic_tree,
             "patched_tree": self.expected, "patches": ["patches/native.patch"]},
        ]}
        (self.package / "manifest.json").write_text(json.dumps(manifest))
        self.git("switch", "--detach", self.upstream)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, msg):
        self.git("add", ".")
        self.git("commit", "-qm", msg)

    def patch(self, name):
        data = subprocess.check_output(["git", "-C", str(self.repo),
                                       "format-patch", "-1", "--stdout"])
        (self.package / "patches" / name).write_bytes(data)

    def head(self):
        return self.git("rev-parse", "HEAD")

    def tree(self):
        return self.git("rev-parse", "HEAD^{tree}")

    def apply(self, *args, ok=True, checkout=None):
        result = subprocess.run([sys.executable, str(self.package / "scripts/apply_patch.py"),
                                 str(checkout or self.repo), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_full_and_idempotent(self):
        self.assertIn("Dry-run only", self.apply("--dry-run"))
        self.assertEqual(self.head(), self.upstream)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn("Applied: full", self.apply())
        self.assertEqual(self.tree(), self.expected)
        head = self.head()
        self.assertIn("Already installed:", self.apply())
        self.assertEqual(self.head(), head)

    def test_previous_generic_upgrade(self):
        self.git("switch", "--detach", self.generic)
        self.assertIn("Applied: upgrade", self.apply())
        self.assertEqual(self.tree(), self.expected)

    def test_reject_dirty_and_unknown(self):
        marker = self.repo / "untracked.txt"
        marker.write_text("dirty")
        self.assertIn("Checkout must be clean", self.apply(ok=False))
        marker.unlink()
        (self.repo / "local.txt").write_text("unknown")
        self.commit("local fork")
        head = self.head()
        self.assertIn("No native patch series", self.apply(ok=False))
        self.assertEqual(self.head(), head)

    def test_detect_chromium_checkout(self):
        chromium = self.repo.parent / "chromium"
        (chromium / "third_party/boringssl").mkdir(parents=True)
        (chromium / "DEPS").write_text("fixture")
        target = chromium / "third_party/boringssl/src"
        self.repo.rename(target)
        self.repo = target
        self.assertIn("Detected Chromium checkout", self.apply(checkout=chromium))
        self.assertEqual(self.tree(), self.expected)
        self.assertEqual((chromium / "DEPS").read_text(), "fixture")

    def test_bad_patch_is_nonmutating(self):
        (self.package / "patches/native.patch").write_text("not a patch\n")
        self.apply(ok=False)
        self.assertEqual(self.head(), self.upstream)
        self.assertEqual(self.git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
