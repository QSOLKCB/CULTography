"""Deterministic content-addressed experiment receipts and replay."""
import hashlib
import json

from .discourse import diffuse
from .masks import adapt
from .echo import investigate
from .emergence import evolve
from .consistency import audit
from .comparison import compare
from .oracle import infer, ModelError

SCHEMA = "cultography.receipt.v1"
EXACT_ENGINE = "0.1.0"
BP_SCHEMA = "cultography.propagation.v1"
BP_ENGINE = "0.2.0"
DISCOURSE_SCHEMA = "cultography.discourse.v1"
DISCOURSE_ENGINE = "0.3.0"
CONSISTENCY_SCHEMA = "cultography.consistency.v1"
CONSISTENCY_ENGINE = "0.4.0"
MASKS_SCHEMA = "cultography.masks.v1"
MASKS_ENGINE = "0.5.0"
ECHO_SCHEMA = "cultography.echo.v1"
ECHO_ENGINE = "0.6.0"
EMERGENCE_SCHEMA = "cultography.emergence.v1"
EMERGENCE_ENGINE = "0.7.0"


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
    payload = {"schema": BP_SCHEMA, "engine": BP_ENGINE,
               "experiment": json.loads(canonical(experiment)),
               "max_rounds": max_rounds, "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_discourse(experiment):
    result = diffuse(experiment)
    payload = {"schema": DISCOURSE_SCHEMA, "engine": DISCOURSE_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_consistency(experiment):
    result = audit(experiment)
    payload = {"schema": CONSISTENCY_SCHEMA, "engine": CONSISTENCY_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_masks(experiment):
    result = adapt(experiment)
    payload = {"schema": MASKS_SCHEMA, "engine": MASKS_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_echo(experiment):
    result = investigate(experiment)
    payload = {"schema": ECHO_SCHEMA, "engine": ECHO_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
    return {"payload": payload, "sha256": digest(payload)}


def run_emergence(experiment):
    result = evolve(experiment)
    payload = {"schema": EMERGENCE_SCHEMA, "engine": EMERGENCE_ENGINE,
               "experiment": json.loads(canonical(experiment)), "result": result}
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
    elif payload.get("schema") not in (SCHEMA, DISCOURSE_SCHEMA, CONSISTENCY_SCHEMA, MASKS_SCHEMA, ECHO_SCHEMA, EMERGENCE_SCHEMA):
        return False
    if set(payload) != fields:
        return False
    try:
        if receipt["sha256"] != digest(payload):
            return False
        if payload["schema"] == BP_SCHEMA:
            if payload["engine"] != BP_ENGINE:
                return False
            replay = run_propagation(payload["experiment"], payload["max_rounds"])
        elif payload["schema"] == DISCOURSE_SCHEMA:
            if payload["engine"] != DISCOURSE_ENGINE:
                return False
            replay = run_discourse(payload["experiment"])
        elif payload["schema"] == CONSISTENCY_SCHEMA:
            if payload["engine"] != CONSISTENCY_ENGINE:
                return False
            replay = run_consistency(payload["experiment"])
        elif payload["schema"] == MASKS_SCHEMA:
            if payload["engine"] != MASKS_ENGINE:
                return False
            replay = run_masks(payload["experiment"])
        elif payload["schema"] == ECHO_SCHEMA:
            if payload["engine"] != ECHO_ENGINE:
                return False
            replay = run_echo(payload["experiment"])
        elif payload["schema"] == EMERGENCE_SCHEMA:
            if payload["engine"] != EMERGENCE_ENGINE:
                return False
            replay = run_emergence(payload["experiment"])
        else:
            if payload["engine"] != EXACT_ENGINE:
                return False
            replay = run(payload["experiment"])
        return canonical(replay) == canonical(receipt)
    except (ModelError, TypeError, ValueError, OverflowError, RecursionError):
        return False
