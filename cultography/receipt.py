"""Deterministic content-addressed experiment receipts and replay."""
import hashlib
import json

from . import __version__
from .comparison import compare
from .oracle import infer, ModelError

SCHEMA = "cultography.receipt.v1"
EXACT_ENGINE = "0.1.0"
BP_SCHEMA = "cultography.propagation.v1"


def canonical(value):
    """Project-specific canonical JSON (not RFC 8785)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def run(experiment):
    result = infer(experiment)
    # Snapshot the JSON input rather than retaining caller-owned references.
    payload = {"schema": SCHEMA, "engine": EXACT_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_propagation(experiment, max_rounds=16):
    result = compare(experiment, max_rounds)
    payload = {"schema": BP_SCHEMA, "engine": __version__,
               "experiment": json.loads(canonical(experiment)),
               "max_rounds": max_rounds, "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def verify(receipt):
    """Check both integrity and exact replay; raise on malformed input."""
    if not isinstance(receipt, dict) or set(receipt) != {"payload", "sha256"}:
        return False
    payload = receipt["payload"]
    if not isinstance(payload, dict):
        return False
    fields = {"schema", "engine", "experiment", "result"}
    if payload.get("schema") == BP_SCHEMA:
        fields.add("max_rounds")
    elif payload.get("schema") != SCHEMA:
        return False
    if set(payload) != fields:
        return False
    try:
        if receipt["sha256"] != digest(payload):
            return False
        if payload["schema"] == BP_SCHEMA:
            if payload["engine"] != __version__:
                return False
            replay = run_propagation(payload["experiment"], payload["max_rounds"])
        else:
            if payload["engine"] != EXACT_ENGINE:
                return False
            replay = run(payload["experiment"])
        return canonical(replay) == canonical(receipt)
    except (ModelError, TypeError, ValueError, OverflowError, RecursionError):
        return False
