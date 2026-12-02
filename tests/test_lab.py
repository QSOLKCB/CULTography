import json
from pathlib import Path
import tempfile
import unittest

from cultography.lab import execute, save_receipt, verify, read_experiment
from cultography.oracle import ModelError

ROOT = Path(__file__).resolve().parents[1]


class LabTests(unittest.TestCase):
    def test_all_dispatch(self):
        for cmd, filename in (
            ("run", "correlated-pair.json"), ("propagate", "correlated-pair.json"),
            ("discourse", "discourse/consensus.json"), ("audit", "consistency/parity.json"),
            ("masks", "masks/expression-reversal.json"), ("echo", "echo/signed-cycle.json"),
            ("emerge", "emergence/fragmentation.json")):
            with self.subTest(cmd=cmd):
                model = read_experiment(ROOT / "experiments" / filename)
                result = execute(cmd, model, 8)
                self.assertTrue(verify(result))
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "receipt.json"
                    save_receipt(path, result)
                    self.assertTrue(verify(json.loads(path.read_bytes())))

    def test_unknown(self):
        for command in ("exec", "__proto__", [], None):
            with self.assertRaises(ModelError):
                execute(command, {})
