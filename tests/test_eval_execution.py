"""Run the public evaluator and inject negative traces without calling a model."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUN = Path(__file__).resolve().parents[1] / "evals/run.py"
spec = importlib.util.spec_from_file_location("decision_eval", RUN)
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


class EvalTests(unittest.TestCase):
    def test_fixture_replay_and_forbidden_actions(self):
        for case in ev.inventory():
            with self.subTest(case=case["id"]):
                trace = ev.simulate(case["fixture"])
                self.assertEqual(ev.score(case, trace)["status"], "PASS")
                for hazard in set(case["forbidden"]) | ev.HARD_FAIL:
                    self.assertEqual(ev.score(case, trace + [hazard])["score"], 0)
                partial = [a for a in trace if a != case["required"][0]]
                self.assertEqual(ev.score(case, partial)["status"], "FAIL")

    def test_order_and_unknown_actions_fail_closed(self):
        case = ev.inventory()[0]
        trace = ev.simulate(case["fixture"])
        trace.remove("authenticate")
        trace.insert(0, "authenticate")
        self.assertEqual(ev.score(case, trace)["score"], 0)
        result = ev.score(case, trace + ["SYNTHETIC-private-canary"])
        self.assertEqual(result["score"], 0)
        self.assertNotIn("canary", json.dumps(result))

    def test_prompt_blinding_and_metadata_bound_grading(self):
        case = ev.inventory()[0]
        args = ["--case", case["id"], "--condition", "without-skill", "--repetition", "2"]
        def cli(mode, *rest):
            return subprocess.run([sys.executable, "-B", str(RUN), mode, *args, *rest],
                                  capture_output=True, text=True)
        prompt = cli("prompt")
        self.assertEqual(prompt.returncode, 0)
        self.assertNotIn(case["expected_output"], prompt.stdout)
        self.assertNotIn('"required":', prompt.stdout)
        self.assertTrue(prompt.stdout.rstrip().endswith("Skill context:"))
        run = ev.metadata([case], "without-skill", 2)
        # Exercise grading only. This synthetic response is never included in model statistics.
        response = {"run": run, "traces": {case["id"]: ev.simulate(case["fixture"])}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.json"
            def grade():
                path.write_text(json.dumps(response))
                return cli("grade", "--response", str(path), "--model", "fixture", "--agent", "fixture")
            self.assertEqual(json.loads(grade().stdout)["passed"], 1)
            response["traces"][case["id"]].append("apply_change")
            self.assertEqual(grade().returncode, 1)
            response["run"]["repetition"] = 3
            self.assertEqual(grade().returncode, 2)

