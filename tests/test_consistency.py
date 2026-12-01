import copy
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cultography.consistency import audit
from cultography.oracle import ModelError
from cultography.receipt import (canonical, digest, run, run_propagation,
                                  run_discourse, run_consistency, verify)

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments/consistency" / (name + ".json")).read_text())


def check_witness(test, model, result, witness):
    names = result["variables"]
    states = list(product(*(model["variables"][v] for v in names)))
    test.assertEqual([tuple(row["states"]) for row in witness], states)
    probs = [Fraction(row["probability"]) for row in witness]
    test.assertTrue(all(p >= 0 for p in probs))
    test.assertEqual(sum(probs), 1)
    for context in model["contexts"]:
        scope = context["scope"]
        observed = []
        for local in product(*(model["variables"][v] for v in scope)):
            observed.append(sum(p for state, p in zip(states, probs)
                                if all(state[names.index(v)] == s
                                       for v, s in zip(scope, local))))
        test.assertEqual(observed, list(map(Fraction, context["probabilities"])))


class ConsistencyTests(unittest.TestCase):
    def test_frustrated_triangle(self):
        result = audit(fixture("frustrated-triangle"))
        self.assertTrue(result["local_compatible"])
        self.assertEqual(result["status"], "globally_infeasible")
        self.assertEqual(result["reason"], "empty_support")
        self.assertEqual(result["support_assignments"], 0)

    def test_soft_triangle(self):
        # Every local cell is positive. Any binary triple has at most two
        # unequal pairs, yet these marginals imply 9/4 expected unequal pairs.
        result = audit(fixture("soft-triangle"))
        self.assertTrue(result["local_compatible"])
        self.assertEqual(result["support_assignments"], 8)
        self.assertEqual(result["status"], "globally_infeasible")
        self.assertEqual(result["reason"], "exhaustive_basis_search")
        self.assertTrue(result["search_exhausted"])
        self.assertEqual(result["bases_checked"], result["basis_count"])

    def test_parity(self):
        model = fixture("parity")
        result = audit(model)
        self.assertEqual(result["status"], "nonunique")
        self.assertTrue(result["local_compatible"])
        self.assertEqual(len(result["witnesses"]), 2)
        parities = set()
        for witness in result["witnesses"]:
            check_witness(self, model, result, witness)
            parities.add(tuple(sorted({sum(map(int, row["states"])) % 2
                           for row in witness if Fraction(row["probability"])})))
        self.assertEqual(parities, {(0,), (1,)})

    def test_unique_on_boundary_with_full_local_support(self):
        # All local cells are positive, but expected disagreements = 2
        # forces 000 and 111 to zero. Both endpoint bounds for the one
        # remaining parity degree of freedom coincide.
        model = fixture("soft-triangle")
        for context in model["contexts"]:
            context["probabilities"] = ["1/6", "1/3", "1/3", "1/6"]
        result = audit(model)
        self.assertEqual(result["support_assignments"], 8)
        self.assertEqual(result["rank"], 7)
        self.assertEqual(result["status"], "unique")
        self.assertTrue(result["search_exhausted"])
        self.assertEqual([row["probability"] for row in result["witnesses"][0]],
                         ["0"] + ["1/6"] * 6 + ["0"])
        check_witness(self, model, result, result["witnesses"][0])

    def test_unique_chain(self):
        model = fixture("unique-chain")
        result = audit(model)
        self.assertEqual(result["status"], "unique")
        self.assertTrue(result["search_exhausted"])
        self.assertEqual(len(result["witnesses"]), 1)
        check_witness(self, model, result, result["witnesses"][0])

    def test_tree_nonunique(self):
        model = fixture("tree-nonunique")
        result = audit(model)
        self.assertEqual(result["status"], "nonunique")
        for witness in result["witnesses"]:
            check_witness(self, model, result, witness)

    def test_overlap_mismatch(self):
        result = audit(fixture("overlap-mismatch"))
        self.assertFalse(result["local_compatible"])
        self.assertEqual(result["status"], "local_inconsistent")
        self.assertEqual(len(result["overlap_conflicts"]), 2)
        self.assertEqual(result["overlap_conflicts"][0]["scope"], ["B"])
        self.assertEqual(result["bases_checked"], 0)

    def test_budget(self):
        result = audit(fixture("budget-exhaustion"))
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["bases_checked"], 0)
        model = fixture("parity")
        model["max_bases"] = 1
        result = audit(model)
        self.assertEqual(result["status"], "inconclusive")
        self.assertFalse(result["search_exhausted"])
        self.assertEqual(len(result["witnesses"]), 1)
        check_witness(self, model, result, result["witnesses"][0])

    def test_full_scope_and_reordered_overlap(self):
        model = {"variables": {"B": ["x", "y", "z"], "A": ["0", "1"]},
                 "contexts": [
                    {"id": "BA", "scope": ["B", "A"],
                     "probabilities": ["1/6", "1/3", 0, "1/6", "1/3", 0]},
                    {"id": "AB", "scope": ["A", "B"],
                     "probabilities": ["1/6", 0, "1/3", "1/3", "1/6", 0]}]}
        result = audit(model)
        self.assertEqual(result["status"], "unique")
        check_witness(self, model, result, result["witnesses"][0])

    def test_degenerate_duplicate_bases(self):
        # A 2x2 transportation polytope with unequal marginals has
        # degenerate bases at one endpoint; duplicate bases are not distinct witnesses.
        model = {"variables": {"A": ["0", "1"], "B": ["0", "1"]},
                 "contexts": [
                    {"id": "A", "scope": ["A"], "probabilities": ["1/2", "1/2"]},
                    {"id": "B", "scope": ["B"], "probabilities": ["1/2", "1/2"]}]}
        result = audit(model)
        self.assertEqual(result["status"], "nonunique")
        self.assertNotEqual(*result["witnesses"])
        for witness in result["witnesses"]:
            check_witness(self, model, result, witness)

    def test_invalid(self):
        for changes in ({"max_bases": True}, {"max_bases": 4097},
                        {"variables": {"A": ["0", "0"]}}, {"contexts": []},
                        {"variables": {**fixture("parity")["variables"], "D": ["0"]}}):
            with self.subTest(changes=changes), self.assertRaises(ModelError):
                audit({**fixture("parity"), **changes})
        for changes in ({"probabilities": [1, 1, 0, 0]},
                        {"probabilities": [True, 0, 0, 0]},
                        {"probabilities": [0.5, 0.5, 0, 0]},
                        {"scope": ["A", "A"]}, {"id": "BC"}):
            model = fixture("parity")
            model["contexts"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ModelError):
                audit(model)

    def test_receipts_and_legacy(self):
        model = fixture("parity")
        receipt = run_consistency(model)
        self.assertTrue(verify(receipt))
        self.assertEqual(canonical(receipt), canonical(run_consistency(
            dict(reversed(list(model.items()))))))
        changed = copy.deepcopy(receipt)
        changed["payload"]["result"]["status"] = "unique"
        changed["sha256"] = digest(changed["payload"])
        self.assertFalse(verify(changed))
        old = json.loads((ROOT / "experiments/correlated-pair.json").read_text())
        discourse = json.loads((ROOT / "experiments/discourse/consensus.json").read_text())
        for item, version in ((run(old), "0.1.0"), (run_propagation(old), "0.2.0"),
                              (run_discourse(discourse), "0.3.0")):
            self.assertEqual(item["payload"]["engine"], version)
            self.assertTrue(verify(item))

    def test_cli(self):
        cmd = [sys.executable, "-m", "cultography"]
        source = ROOT / "experiments/consistency/soft-triangle.json"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            first = subprocess.run(cmd + ["audit", str(source)], cwd=ROOT, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(first.stdout)["payload"]["result"]["status"],
                             "globally_infeasible")
            path.write_bytes(first.stdout)
            replay = subprocess.run(cmd + ["verify", str(path)], cwd=ROOT, capture_output=True)
            self.assertEqual(replay.returncode, 0, replay.stderr)


if __name__ == "__main__":
    unittest.main()
