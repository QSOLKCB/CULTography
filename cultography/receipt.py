"""Deterministic content-addressed experiment receipts and replay."""
import hashlib
import json

from . import __version__
from .oracle import infer, ModelError

SCHEMA = "cultography.receipt.v1"


def canonical(value):
    """Project-specific canonical JSON (not RFC 8785)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def run(experiment):
    result = infer(experiment)
    # Snapshot the JSON input rather than retaining caller-owned references.
    payload = {"schema": SCHEMA, "engine": __version__,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def verify(receipt):
    """Check both integrity and exact replay; raise on malformed input."""
    if not isinstance(receipt, dict) or set(receipt) != {"payload", "sha256"}:
        return False
    payload = receipt["payload"]
    if not isinstance(payload, dict) or set(payload) != {
        "schema", "engine", "experiment", "result"
    }:
        return False
    try:
        if receipt["sha256"] != digest(payload):
            return False
        return canonical(run(payload["experiment"])) == canonical(receipt)
    except (ModelError, TypeError, ValueError, OverflowError, RecursionError):
        return False
