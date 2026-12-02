"""Python authoring workspace and shared laboratory dispatch."""
import json

from . import receipt
from .oracle import ModelError

ENGINES = {
    "run": receipt.run, "propagate": receipt.run_propagation,
    "discourse": receipt.run_discourse, "audit": receipt.run_consistency,
    "masks": receipt.run_masks, "echo": receipt.run_echo,
    "emerge": receipt.run_emergence,
}
MAX_BYTES = 16 * 1024 * 1024


def execute(command, model, max_rounds=16):
    """Use the original engine, not a browser approximation."""
    if not isinstance(command, str) or command not in ENGINES:
        raise ModelError("unknown laboratory engine")
    if command == "propagate":
        result = ENGINES[command](model, max_rounds)
    else:
        result = ENGINES[command](model)
    if len(receipt.canonical(result)) + 1 > MAX_BYTES:
        raise ModelError("receipt exceeds replay input limit")
    return result


def save_receipt(path, result):
    """Write the canonical receipt; callers decide where to store evidence."""
    from pathlib import Path
    data = receipt.canonical(result) + b"\n"
    if len(data) > MAX_BYTES:
        raise ModelError("receipt exceeds replay input limit")
    Path(path).write_bytes(data)


def verify(result):
    return receipt.verify(result)


def read_experiment(path):
    from .__main__ import load
    return load(path)
