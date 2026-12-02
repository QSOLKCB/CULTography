import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cultography.echo import investigate
from cultography.oracle import infer, ModelError
from cultography.receipt import (canonical, digest, run, run_propagation, run_discourse,
                                  run_consistency, run_masks, run_echo, verify)

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments/echo" / (name + ".json")).read_text())


def mul(a, b):
    return [[sum(Fraction(x)*Fraction(y) for x, y in zip(row, col))
             for col in zip(*b)] for row in a]


class EchoTests(unittest.TestCase):
    def test_flat_nonidentity_edges(self):
        result = investigate(fixture("flat-cycle"))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["cycle_rank"], 1)
        self.assertEqual(result["global_section_dimension"], 1)
        comp = result["components"][0]
        self.assertTrue(comp["flat"])
        self.assertEqual(comp["cycles"][0]["transport"], [["1"]])

    def test_signed_cycle(self):
        result = investigate(fixture("signed-cycle"))
        cycle = result["components"][0]["cycles"][0]
        self.assertEqual(cycle["transport"], [["-1"]])
        self.assertFalse(cycle["identity"])
        self.assertFalse(cycle["probe_fixed"])
        self.assertEqual(cycle["probe_return"], ["-1"])
        self.assertEqual(cycle["probe_delta_squared"], "4")
        self.assertEqual(result["global_section_dimension"], 0)

    def test_nontrivial_holonomy_with_fixed_probe(self):
        result = investigate(fixture("fixed-axis"))
        comp = result["components"][0]
        self.assertFalse(comp["flat"])
        self.assertEqual(comp["common_fixed_dimension"], 1)
        self.assertTrue(comp["cycles"][0]["probe_fixed"])
        self.assertEqual(comp["cycles"][0]["fixed_dimension"], 1)
        self.assertEqual(result["global_section_dimension"], 1)

    def test_noncommuting_common_fixed_space(self):
        result = investigate(fixture("noncommuting"))
        comp = result["components"][0]
        a, b = [c["transport"] for c in comp["cycles"]]
        self.assertNotEqual(mul(a, b), mul(b, a))
        self.assertEqual([c["fixed_dimension"] for c in comp["cycles"]], [1, 1])
        self.assertEqual(comp["common_fixed_dimension"], 0)
        self.assertEqual(result["global_section_dimension"], 0)

    def test_forest(self):
        result = investigate(fixture("forest"))
        self.assertEqual(result["cycle_rank"], 0)
        self.assertEqual(result["global_section_dimension"], 3)
        self.assertEqual([c["common_fixed_dimension"] for c in result["components"]], [1, 2])
        self.assertTrue(all(c["flat"] for c in result["components"]))

    def test_orientation_inverse(self):
        model = fixture("noncommuting")
        before = investigate(model)
        edge = model["edges"][1]
        edge["tail"], edge["head"] = edge["head"], edge["tail"]
        edge["tail_map"], edge["head_map"] = edge["head_map"], edge["tail_map"]
        after = investigate(model)
        self.assertEqual(before["global_section_dimension"], after["global_section_dimension"])
        a = before["components"][0]["cycles"][0]["transport"]
        b = after["components"][0]["cycles"][0]["transport"]
        self.assertEqual(mul(a, b), [[1, 0], [0, 1]])

    def test_basis_change_conjugacy(self):
        model = fixture("noncommuting")
        before = investigate(model)
        # New coordinates y_A=G*x_A, so each restriction at A is R*G^-1.
        g = [[2, 0], [0, 1]]
        inverse = [[Fraction(1, 2), 0], [0, 1]]
        model["vertices"]["A"] = [2, 1]
        for edge in model["edges"]:
            edge["tail_map"] = [[str(v) for v in row]
                                for row in mul(edge["tail_map"], inverse)]
        after = investigate(model)
        self.assertEqual(before["global_section_dimension"], after["global_section_dimension"])
        for a, b in zip(before["components"][0]["cycles"], after["components"][0]["cycles"]):
            self.assertEqual(mul(mul(g, a["transport"]), inverse),
                             [[Fraction(v) for v in row] for row in b["transport"]])

    def test_ring_reinforcement(self):
        result = investigate(fixture("single-source-ring"))
        self.assertEqual(result["steps_completed"], 12)
        self.assertEqual(result["status"], "step_limit")
        for tick, count in ((0, 1), (3, 2), (6, 3), (9, 4), (12, 5)):
            node = result["history"][tick]["nodes"]["A"]
            self.assertEqual(node["counts"]["observation"], count)
            self.assertEqual(Fraction(node["naive_posterior"]), Fraction(2**count, 1+2**count))
            self.assertEqual(node["deduplicated_posterior"], "2/3")
        self.assertEqual(result["history"][-1]["nodes"]["A"]["absolute_error"], "10/33")

    def test_diamond_without_cycle(self):
        result = investigate(fixture("diamond"))
        self.assertEqual(result["status"], "quiescent")
        self.assertEqual(result["steps_completed"], 2)
        node = result["history"][-1]["nodes"]["D"]
        self.assertEqual(node["counts"], {"observation": 2})
        self.assertEqual(node["duplicate_count"], 1)
        self.assertEqual(node["naive_posterior"], "4/5")
        self.assertEqual(node["deduplicated_posterior"], "2/3")

    def test_independent_and_shared_ids(self):
        for name, naive, dedup in (("independent-sources", "4/5", "4/5"),
                                    ("shared-id", "1/5", "1/3")):
            node = investigate(fixture(name))["history"][-1]["nodes"]["C"]
            self.assertEqual(node["naive_posterior"], naive)
            self.assertEqual(node["deduplicated_posterior"], dedup)

    def test_oracle_crosscheck_all_evidence_fixtures(self):
        for path in sorted((ROOT / "experiments/echo").glob("*.json")):
            model = json.loads(path.read_text())
            if model["kind"] != "evidence":
                continue
            ratios = {e["id"]: e["likelihood_ratio"] for e in model["events"]}
            for tick in investigate(model)["history"]:
                for v, row in tick["nodes"].items():
                    factors = [{"scope": ["H"], "weights": [1, model["nodes"][v]]}]
                    factors += [{"scope": ["H"], "weights": [1, ratios[eid]]}
                                for eid in row["unique_events"]]
                    result = infer({"variables": {"H": ["0", "1"]},
                                    "factors": factors, "query": ["H"]})
                    self.assertEqual(row["deduplicated_posterior"],
                                     result["marginal"][1]["probability"])

    def test_counterevidence(self):
        node = investigate(fixture("counterevidence"))["history"][-1]["nodes"]["A"]
        self.assertEqual(node["counts"], {"against": 2, "for": 3})
        self.assertEqual(node["deduplicated_posterior"], "1/2")
        self.assertEqual(node["naive_posterior"], "2/3")

    def test_atomic_limits(self):
        model = fixture("single-source-ring")
        full = investigate(model)
        with patch("cultography.echo.MAX_COPIES", 2):
            limited = investigate(model)
        self.assertEqual(limited["status"], "copy_limit")
        self.assertEqual(limited["failed_tick"], 6)
        self.assertEqual(limited["history"], full["history"][:6])
        # At tick 3 the difference 4/5 - 2/3 = 2/15 exceeds
        # the three-bit denominator limit, before the odds do.
        with patch("cultography.discourse.MAX_BITS", 3):
            limited = investigate(model)
        self.assertEqual(limited["status"], "arithmetic_limit")
        self.assertEqual(limited["failed_tick"], 3)
        self.assertEqual(limited["steps_completed"], 2)
        self.assertEqual(limited["history"], full["history"][:3])

    def test_invalid(self):
        for change in ({"steps": True}, {"steps": 13}, {"links": [["A","A"]]},
                       {"links": [["A","B"],["A","B"]]}, {"nodes": {"A": 0}},
                       {"events": []}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaises(ModelError):
                investigate({**fixture("single-source-ring"), **change})
        for change in ({"likelihood_ratio": 0}, {"likelihood_ratio": True},
                       {"seeds": ["A","A"]}, {"seeds": ["Z"]}):
            model = fixture("single-source-ring")
            model["events"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ModelError):
                investigate(model)
        model = fixture("signed-cycle")
        model["edges"][0]["head_map"] = [[0]]
        with self.assertRaises(ModelError):
            investigate(model)
        model["edges"][0]["head_map"] = [[1],[1]]
        model["edges"][0]["tail_map"] = [[1],[1]]
        with self.assertRaises(ModelError):
            investigate(model)

    def test_receipts_and_legacy(self):
        for name in ("noncommuting", "diamond"):
            model = fixture(name)
            before = copy.deepcopy(model)
            receipt = run_echo(model)
            self.assertEqual(model, before)
            self.assertTrue(verify(receipt))
            self.assertEqual(canonical(receipt), canonical(run_echo(
                dict(reversed(list(model.items()))))))
            receipt["payload"]["result"]["status"] = "tampered"
            receipt["sha256"] = digest(receipt["payload"])
            self.assertFalse(verify(receipt))
        for filename, runner, engine in (
            ("correlated-pair.json", run, "0.1.0"),
            ("correlated-pair.json", run_propagation, "0.2.0"),
            ("discourse/consensus.json", run_discourse, "0.3.0"),
            ("consistency/parity.json", run_consistency, "0.4.0"),
            ("masks/expression-reversal.json", run_masks, "0.5.0")):
            receipt = runner(json.loads((ROOT / "experiments" / filename).read_text()))
            self.assertEqual(receipt["payload"]["engine"], engine)
            self.assertTrue(verify(receipt))

    def test_cli(self):
        cmd = [sys.executable, "-m", "cultography"]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "receipt.json"
            for name in ("signed-cycle", "diamond"):
                source = ROOT / "experiments/echo" / (name + ".json")
                result = subprocess.run(cmd + ["echo", str(source)], cwd=ROOT,
                                        capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                target.write_bytes(result.stdout)
                replay = subprocess.run(cmd + ["verify", str(target)], cwd=ROOT,
                                        capture_output=True)
                self.assertEqual(replay.returncode, 0, replay.stderr)


if __name__ == "__main__":
    unittest.main()
