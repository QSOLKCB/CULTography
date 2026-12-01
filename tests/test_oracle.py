import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cultography.oracle import infer, ModelError
from cultography.receipt import canonical, digest, run, verify

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments" / (name + ".json")).read_text())


def probs(result):
    return [Fraction(row["probability"]) for row in result["marginal"]]


class OracleTests(unittest.TestCase):
    def test_pair(self):
        result = infer(fixture("correlated-pair"))
        self.assertEqual(result["partition"], "16")
        self.assertEqual(result["evidence_weight"], "12")
        self.assertEqual(result["evidence_probability"], "3/4")
        self.assertEqual(probs(result), [Fraction(1, 4), Fraction(3, 4)])

    def test_unconditional_pair(self):
        model = fixture("correlated-pair")
        model.pop("evidence")
        model["query"] = ["A", "B"]
        self.assertEqual(probs(infer(model)), list(map(Fraction,
                         ["3/16", "1/16", "3/16", "9/16"])))

    def test_ternary(self):
        result = infer(fixture("ternary-prior"))
        self.assertEqual(result["partition"], "1")
        self.assertEqual(probs(result), list(map(Fraction, ["1/4", "1/2", "1/4"])))

    def test_frustration(self):
        result = infer(fixture("frustrated-triangle"))
        self.assertEqual(result["assignments"], 8)
        self.assertEqual(result["status"], "zero_partition")
        self.assertIsNone(result["marginal"])
        self.assertIsNone(result["evidence_probability"])

    def test_impossible_evidence(self):
        model = {"variables": {"X": ["0", "1"]},
                 "factors": [{"scope": ["X"], "weights": [1, 0]}],
                 "query": ["X"], "evidence": {"X": "1"}}
        result = infer(model)
        self.assertEqual(result["status"], "impossible_evidence")
        self.assertEqual(result["evidence_probability"], "0")
        self.assertIsNone(result["marginal"])

    def test_empty_query_and_constant(self):
        model = {"variables": {"X": ["a", "b"]},
                 "factors": [{"scope": [], "weights": ["2/3"]}], "query": []}
        result = infer(model)
        self.assertEqual(result["partition"], "4/3")
        self.assertEqual(result["marginal"], [{"states": [], "probability": "1"}])

    def test_no_factors(self):
        model = {"variables": {"X": ["b", "a", "c"]}, "factors": [], "query": ["X"]}
        result = infer(model)
        self.assertEqual(result["partition"], "3")
        self.assertEqual([r["states"] for r in result["marginal"]], [["b"], ["a"], ["c"]])
        self.assertEqual(probs(result), [Fraction(1, 3)] * 3)

    def test_scope_and_query_order(self):
        model = {"variables": {"B": ["0", "1"], "A": ["x", "y", "z"]},
                 "factors": [{"scope": ["B", "A"], "weights": [1, 2, 3, 4, 5, 6]}],
                 "query": ["A", "B"]}
        self.assertEqual(probs(infer(model)), [Fraction(i, 21) for i in (1, 4, 2, 5, 3, 6)])

    def test_nonunique_marginals(self):
        # Even and odd parity share all pair marginals but differ jointly.
        model = {"variables": {v: ["0", "1"] for v in "ABC"}, "query": [],
                 "factors": [{"scope": list("ABC"), "weights": [1,0,0,1,0,1,1,0]}]}
        other = copy.deepcopy(model)
        other["factors"][0]["weights"] = [1-w for w in model["factors"][0]["weights"]]
        for query in ("AB", "BC", "AC"):
            model["query"] = other["query"] = list(query)
            self.assertEqual(probs(infer(model)), [Fraction(1, 4)] * 4)
            self.assertEqual(infer(model), infer(other))
        model["query"] = other["query"] = list("ABC")
        self.assertNotEqual(probs(infer(model)), probs(infer(other)))

    def test_large_exact_results(self):
        # 35 individually legal 128-digit factors yield 4,446 digits.
        power = "1" + "0" * 127
        big = "1" + "0" * 4445
        constants = [{"scope": [], "weights": [power]} for _ in range(35)]
        model = {"variables": {"X": ["0"]}, "factors": constants, "query": ["X"]}
        before = sys.get_int_max_str_digits()
        result = infer(model)
        self.assertEqual(result["partition"], big)
        self.assertEqual(result["evidence_weight"], big)
        self.assertEqual(result["evidence_probability"], "1")
        self.assertTrue(verify(run(model)))

        # Also exercise a large denominator in both mass fields.
        model["factors"] = [{"scope": [], "weights": ["1/" + power]}
                            for _ in range(35)]
        result = infer(model)
        self.assertEqual(result["partition"], "1/" + big)
        self.assertEqual(result["evidence_weight"], "1/" + big)
        self.assertTrue(verify(run(model)))

        # Normalized probabilities can have large components too.
        model = {"variables": {"X": ["0", "1"]}, "query": ["X"],
                 "factors": [{"scope": ["X"], "weights": [power, 1]}
                             for _ in range(35)]}
        total = "1" + "0" * 4444 + "1"
        result = infer(model)
        self.assertEqual(result["partition"], total)
        self.assertEqual([r["probability"] for r in result["marginal"]],
                         [big + "/" + total, "1/" + total])
        model["evidence"] = {"X": "1"}
        result = infer(model)
        self.assertEqual(result["evidence_probability"], "1/" + total)
        self.assertEqual(result["evidence_weight"], "1")
        self.assertTrue(verify(run(model)))
        self.assertEqual(sys.get_int_max_str_digits(), before)

    def test_large_cli_receipt(self):
        power = "1" + "0" * 127
        model = {"variables": {"X": ["0"]}, "query": ["X"],
                 "factors": [{"scope": [], "weights": [power]}
                             for _ in range(35)]}
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "model.json"
            receipt = Path(tmp) / "receipt.json"
            source.write_text(json.dumps(model))
            command = [sys.executable, "-X", "int_max_str_digits=4300",
                       "-m", "cultography"]
            first = subprocess.run(command + ["run", str(source)], cwd=ROOT,
                                   capture_output=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(first.stdout)["payload"]["result"]["partition"],
                             "1" + "0" * 4445)
            second = subprocess.run(command + ["run", str(source)], cwd=ROOT,
                                    capture_output=True, check=False)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(first.stdout, second.stdout)
            receipt.write_bytes(first.stdout)
            replay = subprocess.run(command + ["verify", str(receipt)], cwd=ROOT,
                                    capture_output=True, check=False)
            self.assertEqual(replay.returncode, 0, replay.stderr)

    def test_bad_weights(self):
        for weight in (-1, True, 0.5, "1/0", "-1", "1.0", "nan"):
            with self.subTest(weight=weight):
                model = fixture("correlated-pair")
                model["factors"][0]["weights"][0] = weight
                with self.assertRaises(ModelError):
                    infer(model)

    def test_bad_inputs(self):
        changes = [
            {"query": ["A", "A"]}, {"query": ["Z"]}, {"evidence": {"A": "z"}},
            {"variables": {"A": ["0", "0"]}}, {"variables": {"A": []}},
            {"factors": [{"scope": ["A"], "weights": [1]}]},
            {"factors": [{"scope": ["A", "A"], "weights": [1]*4}]},
            {"variables": {str(i): ["0", "1"] for i in range(17)}},
            {"extra": 1},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ModelError):
                infer({**fixture("correlated-pair"), **change})

    def test_evidence_in_query(self):
        model = fixture("correlated-pair")
        model["query"] = ["A"]
        self.assertEqual(probs(infer(model)), [Fraction(0), Fraction(1)])

    def test_receipt_replay_and_tamper(self):
        model = fixture("correlated-pair")
        receipt = run(model)
        self.assertTrue(verify(receipt))
        self.assertEqual(canonical(receipt), canonical(run(dict(reversed(list(model.items()))))))
        model["query"].clear()
        self.assertTrue(verify(receipt))
        receipt["payload"]["result"]["partition"] = "999"
        self.assertFalse(verify(receipt))
        receipt["sha256"] = digest(receipt["payload"])
        self.assertFalse(verify(receipt))

    def test_malformed_receipt(self):
        for value in (None, [], {}, {"payload": {}, "sha256": "x"}):
            self.assertFalse(verify(value))

    def test_cli(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-m", "cultography", *map(str,args)],
                                  cwd=ROOT, capture_output=True, check=False)
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "receipt.json"
            source = ROOT / "experiments" / "correlated-pair.json"
            first = cli("run", source)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(first.stdout, cli("run", source).stdout)
            file.write_bytes(first.stdout)
            self.assertEqual(cli("verify", file).returncode, 0)
            file.write_text('{"x":1,"x":2}')
            self.assertEqual(cli("run", file).returncode, 2)
            file.write_text('{"x":0.1}')
            self.assertEqual(cli("run", file).returncode, 2)
            file.write_text('{}')
            self.assertEqual(cli("verify", file).returncode, 1)


if __name__ == "__main__":
    unittest.main()
