"""Exercise the record CLI on a private synthetic filesystem, including stale writers."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts/deployment_record.py"
ZERO = "0" * 64


class RecordTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.store = self.base / "records"
        self.store.mkdir(mode=0o700)
        self.input = self.base / "proposal"
        self.input.touch(mode=0o600)
        template = (ROOT / "references/deployment-record-template.md").read_text()
        self.record = json.loads(re.search(r"```json\n(.+?)\n```", template, re.S)[1])
        self.today = datetime.now(timezone.utc).date()
        self.record["observed"] = self.today.isoformat()
        self.save_input()

    def save_input(self):
        self.input.write_text(json.dumps(self.record))

    def call(self, action, *args, alias="fixture", key=None, port="22"):
        return subprocess.run([sys.executable, "-IB", str(TOOL), action, "--store", str(self.store),
                               "--alias", alias, "--ssh-port", port, "--host-key", key or self.record["host_key"],
                               "--private-location-verified", *args], capture_output=True, text=True)

    def append(self, head=ZERO, **kw):
        return self.call("append", "--input", str(self.input), "--reviewed-current-facts",
                         "--expected-head", head, **kw)

    def test_create_find_and_update_without_overwriting(self):
        missing = self.call("lookup")
        self.assertIn("MISSING revision=none head=" + ZERO, missing.stdout)
        self.assertEqual(self.append().returncode, 0)
        first = self.store / "00000001/record.json"
        original = first.read_bytes()
        self.assertEqual(first.stat().st_mode & 0o777, 0o600)
        self.assertEqual(first.parent.stat().st_mode & 0o777, 0o700)
        lookup = self.call("lookup")
        self.assertIn("HISTORICAL revision=00000001", lookup.stdout)
        self.assertNotIn(self.record["host_key"], lookup.stdout)
        head = json.loads(original)["digest"]
        self.assertIn("head=" + head, lookup.stdout)
        self.record["checks"]["external_client"] = "PASS"
        self.save_input()
        self.assertEqual(self.append(head).returncode, 0)
        updated = json.loads((self.store / "00000002/record.json").read_text())
        self.assertEqual(updated["previous"], head)
        self.assertEqual(updated["record"], self.record)
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(self.append(head).returncode, 2)

    def test_concurrent_updates_have_one_winner(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.append().returncode, range(4)))
        self.assertEqual(sorted(results), [0, 2, 2, 2])
        self.assertEqual([p.name for p in self.store.iterdir()], ["00000001"])
        self.assertEqual(self.call("lookup").returncode, 0)

    def test_mismatch_ambiguous_alias_and_wrong_proposal(self):
        self.assertEqual(self.append(alias="another").returncode, 2)
        self.assertEqual(self.append().returncode, 0)
        self.assertIn("UNKNOWN record: ambiguous host identity", self.call("lookup", alias="duplicate").stderr)
        self.assertEqual(self.call("lookup", key="SHA256:" + "B" * 42 + "A").returncode, 2)
        self.assertEqual(self.call("lookup", port="2222").returncode, 2)

    def test_history_tamper_gap_and_unrecognized_legacy(self):
        self.assertEqual(self.append().returncode, 0)
        file = self.store / "00000001/record.json"
        file.write_text(file.read_text().replace('"created"', '"reused"'))
        self.assertEqual(self.call("lookup").returncode, 2)
        file.parent.rename(self.store / "00000002")
        self.assertEqual(self.call("lookup").returncode, 2)
        (self.store / "v1.md").write_text("# Deployment record")
        self.assertEqual(self.append().returncode, 2)

    def test_stale_is_history_only_and_requires_current_review(self):
        self.record["observed"] = (self.today - timedelta(days=31)).isoformat()
        self.save_input()
        self.assertEqual(self.append().returncode, 2)
        entry = {"previous": ZERO, "record": self.record}
        entry["digest"] = hashlib.sha256(json.dumps(entry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        revision = self.store / "00000001"
        revision.mkdir(mode=0o700)
        file = revision / "record.json"
        file.touch(mode=0o600)
        file.write_text(json.dumps(entry))
        self.assertIn("STALE revision=00000001", self.call("lookup").stdout)
        self.record["observed"] = self.today.isoformat()
        self.save_input()
        self.assertEqual(self.call("append", "--expected-head", entry["digest"], "--input", str(self.input)).returncode, 2)
        self.assertEqual(self.append(entry["digest"]).returncode, 0)

    def test_bad_schema_secret_fields_and_silent_failure(self):
        for changes in ({"schema": True}, {"schema": 1}, {"password": "SYNTHETIC-leak-canary"},
                        {"clients": ["vless://SYNTHETIC-leak-canary"]}, {"features": [None]},
                        {"checks": {}}, {"admin": "00000000-0000-0000-0000-000000000000"}):
            with self.subTest(changes=changes):
                self.input.write_text(json.dumps({**self.record, **changes}))
                result = self.append()
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("SYNTHETIC", result.stdout + result.stderr)
                self.assertEqual(list(self.store.iterdir()), [])
        for invalid in ("{", json.dumps(self.record).replace('"schema": 2', '"schema": 1, "schema": 2')):
            self.input.write_text(invalid)
            self.assertEqual(self.append().returncode, 2)

    def test_unsafe_input_store_and_history_file(self):
        self.input.chmod(0o644)
        self.assertEqual(self.append().returncode, 2)
        self.input.chmod(0o600)
        self.store.chmod(0o755)
        self.assertEqual(self.append().returncode, 2)
        self.store.chmod(0o700)
        self.assertEqual(self.append().returncode, 0)
        file = self.store / "00000001/record.json"
        file.unlink()
        file.symlink_to(self.input)
        self.assertEqual(self.call("lookup").returncode, 2)
        (self.base / ".git").mkdir()
        self.assertEqual(self.call("lookup").returncode, 2)
