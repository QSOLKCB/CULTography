import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cultography.discourse import diffuse
from cultography.oracle import ModelError
from cultography.receipt import canonical, digest, run, run_propagation, run_discourse, verify

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments/discourse" / (name + ".json")).read_text())


class DiscourseTests(unittest.TestCase):
    def test_consensus(self):
        result = diffuse(fixture("consensus"))
        self.assertEqual(result["status"], "stationary")
        self.assertEqual(result["steps_completed"], 1)
        self.assertEqual([h["energy"] for h in result["history"]], ["2", "0"])
        self.assertEqual(result["history"][-1]["opinions"], {"A": ["0"], "B": ["0"]})
        self.assertTrue(result["history"][-1]["global_section"])

    def test_hidden_coordinate(self):
        result = diffuse(fixture("selective-disclosure"))
        self.assertEqual(result["steps_completed"], 0)
        self.assertEqual(result["history"][0]["opinions"], {"A": ["1", "7"], "B": ["1", "-3"]})
        self.assertEqual(result["expressions"]["AB"], {"tail": ["1"], "head": ["1"], "residual": ["0"]})
        self.assertTrue(result["history"][0]["global_section"])

    def test_opposed_expression(self):
        result = diffuse(fixture("opposed-expression"))
        self.assertEqual(result["steps_completed"], 0)
        self.assertEqual(result["history"][0]["opinions"], {"A": ["-1"], "B": ["1"]})
        self.assertEqual(result["expressions"]["AB"]["tail"], ["1"])
        self.assertEqual(result["expressions"]["AB"]["head"], ["1"])

    def test_pinned_harmonic_not_global_section(self):
        result = diffuse(fixture("pinned-conflict"))
        self.assertEqual(result["steps_completed"], 1)
        self.assertEqual([h["energy"] for h in result["history"]], ["5", "1"])
        final = result["history"][-1]
        self.assertEqual(final["opinions"], {"A": ["-1"], "B": ["0"], "C": ["1"]})
        self.assertTrue(final["stationary"])
        self.assertFalse(final["global_section"])
        self.assertEqual(final["free_gradient_squared"], "0")

    def test_signed_cycle_descent(self):
        result = diffuse(fixture("signed-cycle"))
        self.assertEqual(result["status"], "step_limit")
        self.assertEqual(result["steps_completed"], 8)
        self.assertEqual(result["history"][1]["opinions"], {"A": ["2/3"], "B": ["1"], "C": ["2/3"]})
        energies = [Fraction(h["energy"]) for h in result["history"]]
        self.assertTrue(all(a > b > 0 for a, b in zip(energies, energies[1:])))

    def test_rectangular_first_step(self):
        model = fixture("rectangular")
        model["steps"] = 1
        result = diffuse(model)
        self.assertEqual(result["free_laplacian_trace"], "7")
        self.assertEqual(result["history"][-1]["opinions"], {"A": ["12/7", "24/7"], "B": ["10/7"]})
        self.assertEqual(result["expressions"]["AB"]["residual"], ["-2/7", "-4/7"])
        self.assertEqual(result["history"][-1]["energy"], "10/49")

    def test_orientation(self):
        model = fixture("rectangular")
        original = diffuse(model)
        e = model["edges"][0]
        e["tail"], e["head"] = e["head"], e["tail"]
        e["tail_map"], e["head_map"] = e["head_map"], e["tail_map"]
        reversed_result = diffuse(model)
        self.assertEqual(original["history"], reversed_result["history"])
        self.assertEqual([Fraction(v) for v in original["expressions"]["AB"]["residual"]],
                         [-Fraction(v) for v in reversed_result["expressions"]["AB"]["residual"]])

    def test_isolated_all_pinned_and_zero_steps(self):
        model = {"vertices": {"A": ["-3/2"]}, "edges": [], "step": 1, "steps": 4}
        result = diffuse(model)
        self.assertEqual(result["status"], "stationary")
        self.assertEqual(result["free_laplacian_trace"], "0")
        self.assertEqual(result["history"][0]["opinions"], {"A": ["-3/2"]})
        model = fixture("consensus")
        model["pinned"] = ["A", "B"]
        result = diffuse(model)
        self.assertEqual(result["status"], "stationary")
        self.assertFalse(result["history"][0]["global_section"])
        model.pop("pinned")
        model["steps"] = 0
        self.assertEqual(diffuse(model)["status"], "step_limit")

    def test_invalid_models(self):
        for update in ({"step": 1}, {"step": 0}, {"step": "1/0"}, {"steps": True},
                       {"steps": 65}, {"pinned": ["Z"]}, {"pinned": ["A", "A"]},
                       {"vertices": {"A": [True], "B": [1]}}, {"extra": 0}):
            with self.subTest(update=update), self.assertRaises(ModelError):
                diffuse({**fixture("consensus"), **update})
        for update in ({"tail": "B"}, {"tail_map": [[1, 2]]}, {"head_map": [[1], [2]]},
                       {"tail_map": [[0.5]]}, {"tail_map": [["1/0"]]}):
            model = fixture("consensus")
            model["edges"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ModelError):
                diffuse(model)

    def test_arithmetic_limit_atomic(self):
        # A tiny safe step whose denominator grows every tick.
        # Multiple independent rows with distinct input denominators accelerate growth.
        # Test the limit deterministically using a smaller bound rather than expensive inputs.
        from unittest.mock import patch
        model = fixture("signed-cycle")
        baseline = diffuse(model)
        with patch("cultography.discourse.MAX_BITS", 12):
            limited = diffuse(model)
        self.assertEqual(limited["status"], "arithmetic_limit")
        self.assertEqual(limited["failed_tick"], limited["steps_completed"] + 1)
        self.assertEqual(limited["history"], baseline["history"][:limited["steps_completed"]+1])

    def test_receipt_and_legacy(self):
        model = fixture("signed-cycle")
        receipt = run_discourse(model)
        self.assertTrue(verify(receipt))
        self.assertEqual(canonical(receipt), canonical(run_discourse(
            dict(reversed(list(model.items()))))))
        tampered = copy.deepcopy(receipt)
        tampered["payload"]["result"]["status"] = "stationary"
        tampered["sha256"] = digest(tampered["payload"])
        self.assertFalse(verify(tampered))
        old = json.loads((ROOT / "experiments/correlated-pair.json").read_text())
        for receipt, engine in ((run(old), "0.1.0"), (run_propagation(old), "0.2.0")):
            self.assertEqual(receipt["payload"]["engine"], engine)
            self.assertTrue(verify(receipt))

    def test_cli(self):
        source = ROOT / "experiments/discourse/consensus.json"
        cmd = [sys.executable, "-m", "cultography"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            first = subprocess.run(cmd + ["discourse", str(source)], cwd=ROOT, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            path.write_bytes(first.stdout)
            second = subprocess.run(cmd + ["verify", str(path)], cwd=ROOT, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stderr)


if __name__ == "__main__":
    unittest.main()
