"""Exhaustive finite factor-model inference, with no floating point."""
from fractions import Fraction
from itertools import product
from math import prod
import re

MAX_STATES = 100_000
MAX_VARIABLES = 64
MAX_FACTORS = 128
WEIGHT = re.compile(r"[0-9]{1,128}(?:/[0-9]{1,128})?")


class ModelError(ValueError):
    """Invalid model or unsupported experiment size."""


def _require(condition, message):
    if not condition:
        raise ModelError(message)


def _keys(obj, required, optional=()):
    _require(isinstance(obj, dict), "expected object")
    _require(set(required) <= obj.keys() <= set(required) | set(optional),
             "missing or unknown object fields")


def _name(value):
    return isinstance(value, str) and bool(value) and len(value) <= 128


def _weight(value):
    if type(value) is int:
        _require(0 <= value < 10**128, "integer weight out of range")
    else:
        _require(isinstance(value, str) and WEIGHT.fullmatch(value),
                 "weight must be a nonnegative integer or rational string")
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ModelError("invalid rational weight") from exc


def _scope(value, domains):
    _require(isinstance(value, list) and all(_name(v) for v in value),
             "scope/query must be an array of variable names")
    _require(len(set(value)) == len(value) and all(v in domains for v in value),
             "duplicate or unknown variable")
    return tuple(value)


def _decimal(value):
    """Format a nonnegative integer using bounded decimal chunks.

    Avoid CPython's process-wide integer string conversion limit without
    changing it. Every conversion below is at most nine decimal digits.
    """
    base = 10**9
    chunks = []
    while value >= base:
        value, remainder = divmod(value, base)
        chunks.append(f"{remainder:09d}")
    return str(value) + "".join(reversed(chunks))


def _rational(value):
    """Canonical decimal numerator and optional reduced denominator."""
    numerator = _decimal(value.numerator)
    if value.denominator == 1:
        return numerator
    return numerator + "/" + _decimal(value.denominator)


def infer(experiment):
    """Return exact partition, evidence mass, and conditional joint marginal.

    Variable names are enumerated lexicographically; domains and query/scope
    lists retain input order. Last coordinate varies fastest. No model mutation.
    """
    _keys(experiment, ("variables", "factors", "query"), ("evidence",))
    raw = experiment["variables"]
    _require(isinstance(raw, dict) and 0 < len(raw) <= MAX_VARIABLES,
             "expected 1..64 variables")
    domains = {}
    for name, states in raw.items():
        _require(_name(name), "invalid variable name")
        _require(isinstance(states, list) and 0 < len(states) <= MAX_STATES
                 and all(_name(s) for s in states), "invalid domain")
        _require(len(set(states)) == len(states), "duplicate domain state")
        domains[name] = tuple(states)
    names = tuple(sorted(domains))
    count = prod(len(domains[n]) for n in names)
    _require(count <= MAX_STATES, "assignment limit exceeded")
    query = _scope(experiment["query"], domains)
    evidence = experiment.get("evidence", {})
    _require(isinstance(evidence, dict), "evidence must be an object")
    for name, state in evidence.items():
        _require(_name(name) and name in domains and _name(state)
                 and state in domains[name], "unknown evidence variable/state")
    raw_factors = experiment["factors"]
    _require(isinstance(raw_factors, list) and len(raw_factors) <= MAX_FACTORS,
             "expected up to 128 factors")
    factors = []
    for factor in raw_factors:
        _keys(factor, ("scope", "weights"))
        scope = _scope(factor["scope"], domains)
        weights = factor["weights"]
        _require(isinstance(weights, list)
                 and len(weights) == prod(len(domains[v]) for v in scope),
                 "factor table length mismatch")
        table = dict(zip(product(*(domains[v] for v in scope)),
                         map(_weight, weights)))
        factors.append((scope, table))
    bins = dict.fromkeys(product(*(domains[v] for v in query)), Fraction(0))
    partition = Fraction(0)
    mass = Fraction(0)
    for states in product(*(domains[v] for v in names)):
        assignment = dict(zip(names, states))
        weight = Fraction(1)
        for scope, table in factors:
            weight *= table[tuple(assignment[v] for v in scope)]
            if not weight:
                break
        partition += weight
        if all(assignment[v] == s for v, s in evidence.items()):
            mass += weight
            bins[tuple(assignment[v] for v in query)] += weight
    if partition == 0:
        status = "zero_partition"
    elif mass == 0:
        status = "impossible_evidence"
    else:
        status = "ok"
    return {
        "status": status,
        "assignments": count,
        "partition": _rational(partition),
        "evidence_weight": _rational(mass),
        "evidence_probability": _rational(mass / partition) if partition else None,
        "query": list(query),
        "marginal": [
            {"states": list(states), "probability": _rational(weight / mass)}
            for states, weight in bins.items()
        ] if mass else None,
    }
