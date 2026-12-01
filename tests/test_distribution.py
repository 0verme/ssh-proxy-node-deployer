"""Offline install, one-off and update against two commits in a local Git repository."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True, stderr=subprocess.PIPE).strip()


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        self.source = self.temp / "source"
        git(self.temp, "clone", "--no-local", "--quiet", str(ROOT), str(self.source))
        self.old = git(self.source, "rev-parse", "HEAD")
        self.installed = self.temp / "skills/ssh-proxy-node-deployer"
        self.installed.parent.mkdir()
        self.once = self.temp / "one-off"
        self.checkout(self.once, self.old)

    def checkout(self, dest, pin):
        git(self.temp, "-c", "core.autocrlf=false", "clone", "--no-checkout", str(self.source), str(dest))
        git(dest, "checkout", "--detach", pin)

    def check(self, path, pin, expected=0):
        proc = subprocess.run([sys.executable, "-IB", str(path / "tools/check_package.py"), pin],
                              cwd=self.temp, capture_output=True, text=True)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)

    def test_install_temporary_update_and_rollback(self):
        self.check(self.once, self.old)
        candidate = self.temp / "candidate"
        self.checkout(candidate, self.old)
        candidate.rename(self.installed)
        self.check(self.installed, self.old)
        ref = Path("references/account-initialization.md")
        with (self.source / ref).open("a") as f:
            f.write("\nSynthetic revision marker.\n")
        git(self.source, "add", str(ref))
        git(self.source, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "synthetic update")
        new = git(self.source, "rev-parse", "HEAD")
        self.checkout(candidate, new)
        self.check(candidate, new)
        backup = self.temp / "backup"
        self.installed.rename(backup)
        candidate.rename(self.installed)
        self.check(self.installed, new)
        self.check(self.once, self.old)
        self.check(backup, self.old)
        self.assertNotEqual((self.once / ref).read_bytes(), (self.installed / ref).read_bytes())
        for helper in ("gen_client.py", "deployment_record.py", "host_checks.py"):
            subprocess.run([sys.executable, "-IB", str(self.installed / "scripts" / helper), "--help"],
                           cwd=self.temp, check=True, capture_output=True)
        shutil.copyfile(self.once / ref, self.installed / ref)
        self.check(self.installed, new, expected=1)
        self.installed.rename(candidate)
        backup.rename(self.installed)
        self.check(self.installed, self.old)

    def test_missing_dependency_overlays_links_and_wrong_pin(self):
        self.check(self.once, "main", expected=1)
        self.check(self.once, "a" * 40, expected=1)
        helper = self.once / "scripts/private_files.py"
        original = helper.read_bytes()
        helper.unlink()
        self.check(self.once, self.old, expected=1)
        helper.symlink_to(self.source / "scripts/private_files.py")
        self.check(self.once, self.old, expected=1)
        helper.unlink()
        helper.write_bytes(original)
        overlay = helper.with_name("private_files.so")
        overlay.touch()
        self.check(self.once, self.old, expected=1)
        overlay.unlink()
        with (self.once / "README.md").open("a") as f:
            f.write("\n[broken](references/missing.md)\n")
        self.check(self.once, self.old, expected=1)

        git(self.once, "add", "README.md")
        git(self.once, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "broken local route")
        self.check(self.once, git(self.once, "rev-parse", "HEAD"), expected=1)
