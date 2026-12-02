import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cultography.discourse import diffuse
from cultography.masks import adapt
from cultography.oracle import ModelError
from cultography.receipt import (canonical, digest, run, run_propagation,
                                  run_discourse, run_consistency, run_masks, verify)

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments/masks" / (name + ".json")).read_text())


class MasksTests(unittest.TestCase):
    def test_expression_reversal(self):
        result = adapt(fixture("expression-reversal"))
        self.assertEqual(result["status"], "stationary")
        self.assertEqual(result["steps_completed"], 1)
        last = result["history"][-1]
        self.assertEqual(last["opinions"], {"A": ["-1"], "B": ["1"]})
        self.assertEqual(last["maps"]["AB"], {"tail_map": [["-1"]], "head_map": [["1"]]})
        self.assertEqual(last["expressions"]["AB"], {"tail": ["1"], "head": ["1"], "residual": ["0"]})
        self.assertEqual(last["private_drift_squared"], "0")
        self.assertEqual(last["map_drift_squared"], "4")
        self.assertTrue(last["global_section"])

    def test_zero_map_collapse(self):
        last = adapt(fixture("zero-map-collapse"))["history"][-1]
        self.assertEqual(last["map_step"], "1/2")
        self.assertEqual(last["energy"], "0")
        self.assertEqual(last["map_norm_squared"], "0")
        self.assertEqual(last["private_drift_squared"], "0")

    def test_regularized_stationarity(self):
        result = adapt(fixture("regularized-expression"))
        last = result["history"][-1]
        self.assertEqual(result["status"], "stationary")
        self.assertEqual(last["map_step"], "1/2")
        self.assertEqual(last["maps"]["AB"]["tail_map"], [["0"]])
        self.assertEqual(last["energy"], "1/2")
        self.assertEqual(last["regularizer"], "1/2")
        self.assertEqual(last["objective"], "1")
        self.assertFalse(last["global_section"])

    def test_private_consensus_matches_fixed_engine(self):
        model = fixture("private-consensus")
        result = adapt(model)
        fixed = diffuse({"vertices": model["vertices"], "edges": model["edges"],
                         "step": model["opinion_step"], "steps": model["steps"]})
        self.assertEqual(result["status"], fixed["status"])
        self.assertEqual([(h["opinions"], h["energy"]) for h in result["history"]],
                         [(h["opinions"], h["energy"]) for h in fixed["history"]])
        self.assertEqual(result["history"][-1]["map_drift_squared"], "0")
        self.assertEqual(result["history"][-1]["private_drift_squared"], "2")

    def test_alternating_not_simultaneous(self):
        last = adapt(fixture("coupled"))["history"][-1]
        self.assertEqual(last["opinions"], {"A": ["-1/2"], "B": ["1/2"]})
        self.assertEqual(last["maps"]["AB"]["tail_map"], [["1/2"]])
        self.assertEqual(last["energy"], "9/32")
        self.assertEqual(last["private_drift_squared"], "1/2")
        self.assertEqual(last["map_drift_squared"], "1/4")

    def test_context_dependence(self):
        result = adapt(fixture("context-dependent"))
        last = result["history"][-1]
        self.assertEqual(last["opinions"]["A"], ["1"])
        self.assertEqual(last["maps"]["AB"]["tail_map"], [["1"]])
        self.assertEqual(last["maps"]["AC"]["tail_map"], [["-7/8"]])
        self.assertEqual(last["private_drift_squared"], "0")
        self.assertEqual(last["energy"], "1/128")

    def test_rectangular_and_orientation(self):
        model = fixture("rectangular")
        original = adapt(model)
        first = original["history"][1]
        self.assertEqual(first["map_step"], "1/40")
        self.assertEqual(first["maps"]["AB"]["tail_map"], [["9/10", "-1/5"], ["-1/5", "3/5"]])
        self.assertEqual(first["energy"], "5/2")
        e = model["edges"][0]
        e["tail"], e["head"] = e["head"], e["tail"]
        e["tail_map"], e["head_map"] = e["head_map"], e["tail_map"]
        e["adapt_tail"], e["adapt_head"] = e["adapt_head"], True
        reversed_result = adapt(model)
        self.assertEqual([h["objective"] for h in original["history"]],
                         [h["objective"] for h in reversed_result["history"]])

    def test_all_fixtures_descend(self):
        for path in sorted((ROOT / "experiments/masks").glob("*.json")):
            with self.subTest(path=path):
                model = json.loads(path.read_text())
                before = copy.deepcopy(model)
                result = adapt(model)
                self.assertEqual(model, before)
                objective = [Fraction(h["objective"]) for h in result["history"]]
                self.assertTrue(all(a > b for a, b in zip(objective, objective[1:])))

    def test_disabled_blocks_and_zero_ticks(self):
        model = fixture("expression-reversal")
        model["map_step"] = 0
        self.assertEqual(adapt(model)["status"], "stationary")
        self.assertFalse(adapt(model)["history"][0]["global_section"])
        model["map_step"] = 1
        model["steps"] = 0
        self.assertEqual(adapt(model)["status"], "step_limit")
        model["edges"] = []
        self.assertEqual(adapt(model)["status"], "stationary")

    def test_atomic_arithmetic_limit(self):
        model = fixture("coupled")
        model["steps"] = 4
        full = adapt(model)
        with patch("cultography.discourse.MAX_BITS", 6):
            limited = adapt(model)
        self.assertEqual(limited["status"], "arithmetic_limit")
        self.assertEqual(limited["failed_tick"], limited["steps_completed"] + 1)
        self.assertEqual(limited["history"], full["history"][:limited["steps_completed"]+1])

    def test_invalid(self):
        for change in ({"map_step": -1}, {"opinion_step": True},
                       {"regularization": "-1/2"}, {"steps": 33}, {"steps": True},
                       {"pinned": ["Z"]}, {"unknown": 1}):
            with self.subTest(change=change), self.assertRaises(ModelError):
                adapt({**fixture("expression-reversal"), **change})
        model = fixture("expression-reversal")
        model["edges"][0]["adapt_tail"] = 1
        with self.assertRaises(ModelError):
            adapt(model)

    def test_receipts_and_legacy(self):
        model = fixture("context-dependent")
        receipt = run_masks(model)
        self.assertTrue(verify(receipt))
        self.assertEqual(canonical(receipt), canonical(run_masks(
            dict(reversed(list(model.items()))))))
        altered = copy.deepcopy(receipt)
        altered["payload"]["result"]["history"][-1]["energy"] = "0"
        altered["sha256"] = digest(altered["payload"])
        self.assertFalse(verify(altered))
        exact = json.loads((ROOT / "experiments/correlated-pair.json").read_text())
        discourse = json.loads((ROOT / "experiments/discourse/consensus.json").read_text())
        consistency = json.loads((ROOT / "experiments/consistency/parity.json").read_text())
        for item, engine in ((run(exact), "0.1.0"), (run_propagation(exact), "0.2.0"),
                             (run_discourse(discourse), "0.3.0"),
                             (run_consistency(consistency), "0.4.0")):
            self.assertEqual(item["payload"]["engine"], engine)
            self.assertTrue(verify(item))

    def test_cli(self):
        cmd = [sys.executable, "-m", "cultography"]
        source = ROOT / "experiments/masks/expression-reversal.json"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            first = subprocess.run(cmd + ["masks", str(source)], cwd=ROOT, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            path.write_bytes(first.stdout)
            replay = subprocess.run(cmd + ["verify", str(path)], cwd=ROOT, capture_output=True)
            self.assertEqual(replay.returncode, 0, replay.stderr)


if __name__ == "__main__":
    unittest.main()
