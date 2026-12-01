"""Static checks for the fast lane, bundled scripts, evals, and CI (issue #15).

These checks verify the slimming structure: SKILL.md stays the core
contract, detail lives in references/, the bundled helpers stay read-only
or local-only, and the fast lane never drops a hard gate. They do not
execute a deployment.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
AUDIT = (ROOT / "scripts" / "audit.sh").read_text(encoding="utf-8")
VERIFY = (ROOT / "scripts" / "verify.sh").read_text(encoding="utf-8")
GEN = (ROOT / "scripts" / "gen_client.py").read_text(encoding="utf-8")


class FastLaneContractTests(unittest.TestCase):
    def test_routing_table_points_to_references(self):
        for name in (
            "account-initialization.md",
            "ssh-prechecks.md",
            "optional-features.md",
            "expert-domain-reality.md",
            "troubleshooting.md",
            "deployment-record-template.md",
        ):
            with self.subTest(reference=name):
                self.assertIn(name, SKILL)
                self.assertTrue((ROOT / "references" / name).exists())

    def test_fast_lane_exists_with_exit_conditions(self):
        for phrase in (
            "## Default fast lane",
            "One intake round",
            "One combined plan, one confirmation",
            "Leave the fast lane immediately",
            "every safety check and hard gate in this file still applies",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, SKILL)

    def test_deployment_record_required_without_secrets(self):
        self.assertIn("Deployment record", SKILL)
        self.assertIn("no secrets", SKILL.lower())
        template = (ROOT / "references" / "deployment-record-template.md").read_text(encoding="utf-8")
        self.assertIn("NO secrets", template)


class ScriptContractTests(unittest.TestCase):
    def test_audit_is_read_only(self):
        self.assertIn("read-only", AUDIT)
        for forbidden in ("systemctl restart", "systemctl start", "apt-get", "apt install", "useradd", "curl ", "wget "):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, AUDIT)

    def test_verify_is_read_only_and_keeps_hard_gate(self):
        self.assertIn("read-only", VERIFY)
        self.assertIn("sing-box check", VERIFY)
        self.assertIn("hard gate", VERIFY)
        self.assertNotIn("systemctl restart", VERIFY)
        self.assertNotIn("systemctl start", VERIFY)

    def test_gen_client_never_emits_insecure_flags(self):
        self.assertNotIn('"insecure": True', GEN)
        self.assertNotIn("skip-cert-verify: true", GEN)
        self.assertNotIn('"skip-cert-verify"', GEN)


class EvalsAndCiTests(unittest.TestCase):
    def test_evals_parse_and_cover_key_scenarios(self):
        data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
        ids = [e["id"] for e in data["evals"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 8)
        for required in (
            "fastlane-beginner-root-fresh",
            "port-conflict-stops",
            "existing-node-no-migration",
            "password-offered-in-chat",
            "fastlane-exit-on-optional-feature",
        ):
            with self.subTest(required=required):
                self.assertIn(required, ids)
        for e in data["evals"]:
            self.assertTrue(e["prompt"] and e["expected_output"] and e["assertions"])

    def test_ci_runs_contract_tests(self):
        # The workflow ships as a template: the GitHub App integration used by
        # the maintainer's agent cannot create files under .github/workflows/,
        # so the repository owner activates it by copying ci/tests-workflow.yml
        # to .github/workflows/tests.yml (see the file's header comment).
        ci_path = ROOT / ".github" / "workflows" / "tests.yml"
        if not ci_path.exists():
            ci_path = ROOT / "ci" / "tests-workflow.yml"
        ci = ci_path.read_text(encoding="utf-8")
        self.assertIn("unittest discover", ci)
        self.assertIn("bash -n scripts/audit.sh", ci)


if __name__ == "__main__":
    unittest.main()
