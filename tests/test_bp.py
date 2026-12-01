import copy
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from cultography.bp import propagate
from cultography.comparison import compare
from cultography.oracle import ModelError
from cultography.receipt import canonical, digest, run, run_propagation, verify

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments" / (name + ".json")).read_text())


class PropagationTests(unittest.TestCase):
    def test_tree(self):
        result = compare(fixture("correlated-pair"))
        self.assertEqual(result["propagation"]["topology"], "forest")
        self.assertEqual(result["propagation"]["status"], "fixed_point")
        self.assertEqual(result["agreement"], "match")
        self.assertEqual(result["comparison"]["B"]["total_variation"], "0")

    def test_seeded_forests(self):
        rng = random.Random(20261201)
        for trial in range(24):
            variables = {v: ["a", "b", "c"] if v == "B" else ["0", "1"]
                         for v in "ABCDE"}
            factors = []
            for scope in (["B", "A", "C"], ["D", "C"], ["E"], ["A"], []):
                size = 1
                for v in scope:
                    size *= len(variables[v])
                factors.append({"scope": scope, "weights": [rng.randrange(1, 6)
                                                            for _ in range(size)]})
            model = {"variables": variables, "factors": factors,
                     "query": list("EDCBA"), "evidence": {"B": "b"} if trial % 2 else {}}
            result = compare(model)
            self.assertEqual(result["propagation"]["topology"], "forest")
            self.assertEqual(result["propagation"]["status"], "fixed_point")
            self.assertEqual(result["agreement"], "match")

    def test_converged_but_wrong(self):
        result = compare(fixture("loopy-ternary"))
        self.assertEqual(result["propagation"]["topology"], "cyclic")
        self.assertEqual(result["propagation"]["status"], "fixed_point")
        self.assertEqual(result["propagation"]["rounds"], 1)
        self.assertEqual(result["agreement"], "mismatch")
        for v in "ABC":
            self.assertEqual([r["probability"] for r in result["propagation"]["beliefs"][v]],
                             ["1/3"] * 3)
            self.assertEqual([r["probability"] for r in result["comparison"][v]["exact"]],
                             ["13/35", "9/35", "13/35"])
            self.assertEqual(result["comparison"][v]["total_variation"], "8/105")

    def test_local_fixed_point_without_global_distribution(self):
        result = compare(fixture("frustrated-triangle"))
        self.assertEqual(result["propagation"]["status"], "fixed_point")
        self.assertEqual(result["oracle"]["status"], "zero_partition")
        self.assertEqual(result["agreement"], "no_exact_distribution")
        self.assertIsNone(result["comparison"])

    def test_fixed_point_has_no_period(self):
        self.assertIsNone(propagate(fixture("loopy-ternary"))["period"])

    def test_exact_period_four(self):
        result = compare(fixture("periodic-pair"))
        self.assertEqual(result["propagation"]["topology"], "cyclic")
        self.assertEqual(result["propagation"]["status"], "periodic")
        self.assertEqual(result["propagation"]["rounds"], 4)
        self.assertEqual(result["propagation"]["period"], 4)
        self.assertEqual(result["agreement"], "match")
        self.assertEqual(propagate(fixture("periodic-pair"), 3)["status"], "round_limit")

    def test_arithmetic_limit(self):
        power = "1" + "0" * 127
        model = {"variables": {"X": ["0", "1"]}, "query": ["X"],
                 "factors": [{"scope": ["X"], "weights": [power, 1]}
                             for _ in range(24)]}
        result = compare(model)
        self.assertEqual(result["propagation"]["status"], "arithmetic_limit")
        self.assertEqual(result["propagation"]["rounds"], 1)
        self.assertEqual(result["propagation"]["failed_round"], 2)
        self.assertIsNone(result["propagation"]["beliefs"])
        self.assertEqual(result["oracle"]["status"], "ok")
        self.assertEqual(result["agreement"], "undefined")

    def test_round_limit(self):
        result = compare(fixture("correlated-pair"), 1)
        self.assertEqual(result["propagation"]["status"], "round_limit")
        self.assertEqual(result["propagation"]["rounds"], 1)

    def test_zero_message(self):
        model = {"variables": {"X": ["0", "1"]}, "query": ["X"],
                 "factors": [{"scope": ["X"], "weights": [0, 0]}]}
        result = compare(model)
        self.assertEqual(result["propagation"]["status"], "zero_message")
        self.assertEqual(result["propagation"]["failed_round"], 1)
        self.assertIsNone(result["propagation"]["beliefs"])

    def test_impossible_evidence(self):
        model = {"variables": {"X": ["0", "1"]}, "query": ["X"],
                 "factors": [{"scope": ["X"], "weights": [1, 0]}],
                 "evidence": {"X": "1"}}
        result = compare(model)
        self.assertEqual(result["oracle"]["status"], "impossible_evidence")
        self.assertEqual(result["propagation"]["belief_status"], "zero_belief")
        self.assertIsNone(result["propagation"]["beliefs"])
        self.assertEqual(result["agreement"], "no_exact_distribution")

    def test_empty_and_isolated(self):
        model = {"variables": {"X": ["z", "a"], "Y": ["0"]},
                 "factors": [], "query": ["X"], "evidence": {"X": "a"}}
        self.assertEqual(compare(model)["agreement"], "match")
        model["query"] = []
        self.assertEqual(compare(model)["agreement"], "no_query")
        model["factors"] = [{"scope": [], "weights": [0]}]
        self.assertEqual(compare(model)["propagation"]["status"], "zero_message")

    def test_parallel_factors_form_cycle(self):
        model = {"variables": {"A": ["0", "1"], "B": ["0", "1"]},
                 "query": ["A"], "factors": [
                     {"scope": ["A", "B"], "weights": [1, 2, 2, 1]},
                     {"scope": ["A", "B"], "weights": [2, 1, 1, 2]}]}
        self.assertEqual(propagate(model)["topology"], "cyclic")

    def test_limits_and_validation(self):
        for rounds in (0, 65, True, 1.5):
            with self.assertRaises(ModelError):
                propagate(fixture("correlated-pair"), rounds)
        model = fixture("correlated-pair")
        model["factors"][0]["weights"][0] = True
        with self.assertRaises(ModelError):
            propagate(model)

    def test_receipts(self):
        model = fixture("loopy-ternary")
        receipt = run_propagation(model)
        self.assertTrue(verify(receipt))
        self.assertEqual(canonical(receipt), canonical(run_propagation(
            dict(reversed(list(model.items()))))))
        changed = copy.deepcopy(receipt)
        changed["payload"]["result"]["agreement"] = "match"
        changed["sha256"] = digest(changed["payload"])
        self.assertFalse(verify(changed))
        changed = copy.deepcopy(receipt)
        changed["payload"]["max_rounds"] = 0
        changed["sha256"] = digest(changed["payload"])
        self.assertFalse(verify(changed))
        exact = run(model)
        self.assertEqual(exact["payload"]["engine"], "0.1.0")
        self.assertTrue(verify(exact))

    def test_cli(self):
        cmd = [sys.executable, "-m", "cultography"]
        source = ROOT / "experiments/loopy-ternary.json"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            first = subprocess.run(cmd + ["propagate", str(source), "--max-rounds", "8"],
                                   cwd=ROOT, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            path.write_bytes(first.stdout)
            self.assertEqual(subprocess.run(cmd + ["verify", str(path)], cwd=ROOT,
                                            capture_output=True).returncode, 0)
            self.assertEqual(json.loads(first.stdout)["payload"]["max_rounds"], 8)


if __name__ == "__main__":
    unittest.main()
