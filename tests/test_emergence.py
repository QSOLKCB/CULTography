import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cultography.emergence import evolve
from cultography.oracle import ModelError
from cultography.receipt import (canonical, digest, run, run_propagation, run_discourse,
                                  run_consistency, run_masks, run_echo, run_emergence, verify)

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments/emergence" / (name + ".json")).read_text())


class EmergenceTests(unittest.TestCase):
    def test_fragmentation(self):
        result = evolve(fixture("fragmentation"))
        initial, split, final = result["history"]
        self.assertEqual(result["status"], "fixed_point")
        self.assertEqual(initial["component_count"], 1)
        self.assertEqual(split["components"], [["A", "B"], ["C", "D"]])
        self.assertEqual(split["removed_edges"], [["B", "C"]])
        self.assertEqual(split["splits"], [{"before": ["A", "B", "C", "D"],
                                          "after": [["A", "B"], ["C", "D"]]}])
        self.assertEqual(split["merges"], [])
        self.assertEqual(initial["private_variance"],
                         {"mean": "0", "total": "1", "within": "1", "between": "0"})
        self.assertEqual(split["private_variance"],
                         {"mean": "0", "total": "1", "within": "0", "between": "1"})
        self.assertEqual(split["private_edge_disagreement"], "0")
        self.assertEqual(split["private_pair_disagreement"], "8/3")
        self.assertEqual(final["splits"], [])

    def test_formation(self):
        result = evolve(fixture("formation"))
        joined = result["history"][1]
        self.assertEqual(joined["added_edges"], [["A", "B"], ["C", "D"]])
        self.assertEqual(len(joined["merges"]), 2)
        self.assertEqual(joined["component_count"], 2)
        self.assertIsNone(result["history"][0]["private_edge_disagreement"])

    def test_reconnection(self):
        result = evolve(fixture("reconnection"))
        history = result["history"]
        self.assertEqual([h["component_count"] for h in history], [1, 2, 2, 2, 2, 1, 1])
        self.assertEqual(history[1]["removed_edges"], [["A", "B"]])
        self.assertEqual(history[5]["added_edges"], [["A", "B"]])
        self.assertEqual(history[5]["public"], {"A": "-243/1024", "B": "243/1024"})
        self.assertTrue(all(h["private"] == {"A": "0", "B": "0"} for h in history))
        self.assertEqual(result["status"], "step_limit")

    def test_masked_agreement(self):
        final = evolve(fixture("masked-agreement"))["history"][-1]
        self.assertEqual(final["component_count"], 1)
        self.assertEqual(final["public_edge_disagreement"], "0")
        self.assertEqual(final["private_edge_disagreement"], "4")
        self.assertEqual(final["expression_gap"], "1")
        self.assertEqual(final["private_variance"]["total"], "1")
        self.assertEqual(final["public_variance"]["total"], "0")

    def test_consensus_and_periodic(self):
        fixed = evolve(fixture("fixed-consensus"))
        self.assertEqual(fixed["status"], "fixed_point")
        self.assertEqual(fixed["history"][1]["private"], {"A": "0", "B": "0"})
        self.assertEqual(fixed["history"][1]["public"], {"A": "0", "B": "0"})
        periodic = evolve(fixture("oscillation"))
        self.assertEqual(periodic["status"], "periodic")
        self.assertEqual(periodic["period"], 2)
        self.assertEqual(periodic["steps_completed"], 2)
        self.assertEqual(periodic["history"][0]["private"], periodic["history"][2]["private"])

    def test_synchronous_social_update(self):
        model = fixture("masked-agreement")
        model["agents"]["A"]["public"] = -1
        model["agents"]["B"]["public"] = 1
        model["edges"] = [["A", "B"]]
        model["rewire"] = False
        model["social_rate"] = 1
        model["steps"] = 1
        final = evolve(model)["history"][-1]
        self.assertEqual(final["public"], {"A": "1", "B": "-1"})
        self.assertEqual(final["private"], {"A": "-1", "B": "1"})

    def test_allowed_edges_and_hysteresis_boundaries(self):
        final = evolve(fixture("allowed-links"))["history"][-1]
        self.assertEqual(final["components"], [["A", "B"], ["C"]])
        model = fixture("masked-agreement")
        model["basis"] = "private"
        model["leave"] = 2
        model["join"] = 1
        model["edges"] = [["A", "B"]]
        self.assertEqual(evolve(model)["history"][-1]["edges"], [["A", "B"]])
        model["edges"] = []
        self.assertEqual(evolve(model)["history"][-1]["edges"], [])
        model["join"] = 2
        self.assertEqual(evolve(model)["history"][-1]["edges"], [["A", "B"]])

    def test_sweeps(self):
        runs = evolve(fixture("threshold-sweep"))["runs"]
        self.assertEqual([r["id"] for r in runs], ["narrow", "medium", "wide", "fixed"])
        self.assertEqual([r["result"]["history"][-1]["component_count"] for r in runs],
                         [2, 2, 1, 1])
        self.assertEqual([len(r["result"]["history"][-1]["edges"]) for r in runs],
                         [2, 2, 6, 3])
        runs = evolve(fixture("expression-sweep"))["runs"]
        self.assertEqual([r["result"]["history"][-1]["component_count"] for r in runs],
                         [2, 1, 2])

    def test_isolate_and_zero_steps(self):
        model = fixture("masked-agreement")
        model["agents"] = {"A": {"private": -1, "public": 1}}
        model["private_rate"] = 1
        model["anchor_rate"] = "1/2"
        model["steps"] = 1
        final = evolve(model)["history"][-1]
        self.assertEqual(final["private"], {"A": "-1"})
        self.assertEqual(final["public"], {"A": "0"})
        self.assertIsNone(final["public_pair_disagreement"])
        self.assertIsNone(final["public_edge_disagreement"])
        model["steps"] = 0
        self.assertEqual(evolve(model)["status"], "step_limit")
        self.assertEqual(evolve(model)["steps_completed"], 0)

    def test_atomic_arithmetic_limit(self):
        model = fixture("reconnection")
        full = evolve(model)
        with patch("cultography.discourse.MAX_BITS", 8):
            limited = evolve(model)
        self.assertEqual(limited["status"], "arithmetic_limit")
        self.assertEqual(limited["failed_tick"], limited["steps_completed"]+1)
        self.assertEqual(limited["history"], full["history"][:limited["steps_completed"]+1])

    def test_all_fixtures_invariants_and_replay(self):
        for path in sorted((ROOT / "experiments/emergence").glob("*.json")):
            with self.subTest(path=path):
                model = json.loads(path.read_text())
                before = copy.deepcopy(model)
                receipt = run_emergence(model)
                self.assertEqual(model, before)
                self.assertTrue(verify(receipt))
                self.assertEqual(canonical(receipt), canonical(run_emergence(model)))
                result = receipt["payload"]["result"]
                results = [r["result"] for r in result["runs"]] if result["kind"] == "sweep" else [result]
                for run_result in results:
                    for h in run_result["history"]:
                        for values in (h["private"], h["public"]):
                            self.assertTrue(all(-1 <= Fraction(v) <= 1 for v in values.values()))
                            self.assertEqual(sorted(values), sorted(v for c in h["components"] for v in c))
                        for field in ("private_variance", "public_variance"):
                            var = h[field]
                            self.assertEqual(Fraction(var["total"]),
                                             Fraction(var["within"])+Fraction(var["between"]))

    def test_invalid(self):
        for change in ({"steps": True}, {"steps": 25}, {"join": 2, "leave": 1},
                       {"anchor_rate": 1, "social_rate": 1}, {"private_rate": -1},
                       {"basis": "other"}, {"rewire": 1}, {"edges": [["A", "A"]]},
                       {"edges": [["A", "B"], ["B", "A"]]},
                       {"edges": [["A", "B"]], "allowed_edges": []},
                       {"agents": {"A": {"private": 2, "public": 0}}}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaises(ModelError):
                evolve({**fixture("masked-agreement"), **change})
        model = fixture("threshold-sweep")
        model["variants"][0]["overrides"] = {"steps": 1}
        with self.assertRaises(ModelError):
            evolve(model)
        model = fixture("threshold-sweep")
        model["variants"][1]["id"] = model["variants"][0]["id"]
        with self.assertRaises(ModelError):
            evolve(model)

    def test_receipts_and_legacy(self):
        receipt = run_emergence(fixture("fragmentation"))
        receipt["payload"]["result"]["history"][1]["component_count"] = 1
        receipt["sha256"] = digest(receipt["payload"])
        self.assertFalse(verify(receipt))
        for filename, runner, engine in (
            ("correlated-pair.json", run, "0.1.0"),
            ("correlated-pair.json", run_propagation, "0.2.0"),
            ("discourse/consensus.json", run_discourse, "0.3.0"),
            ("consistency/parity.json", run_consistency, "0.4.0"),
            ("masks/expression-reversal.json", run_masks, "0.5.0"),
            ("echo/signed-cycle.json", run_echo, "0.6.0")):
            item = runner(json.loads((ROOT / "experiments" / filename).read_text()))
            self.assertEqual(item["payload"]["engine"], engine)
            self.assertTrue(verify(item))

    def test_cli(self):
        cmd = [sys.executable, "-m", "cultography"]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "receipt.json"
            for name in ("reconnection", "threshold-sweep"):
                source = ROOT / "experiments/emergence" / (name + ".json")
                result = subprocess.run(cmd + ["emerge", str(source)], cwd=ROOT, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                target.write_bytes(result.stdout)
                replay = subprocess.run(cmd + ["verify", str(target)], cwd=ROOT, capture_output=True)
                self.assertEqual(replay.returncode, 0, replay.stderr)


if __name__ == "__main__":
    unittest.main()
