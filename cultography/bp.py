"""Exact-rational synchronous sum-product, independent of enumeration.

Only singleton beliefs are estimated; no product-of-marginals joint is claimed.
"""
from fractions import Fraction
from itertools import product
from math import prod

from .oracle import (_keys, _name, _scope, _weight, _require, _rational,
                     MAX_STATES, MAX_VARIABLES, MAX_FACTORS, ModelError)

MAX_ROUNDS = 64
MAX_BITS = 8192
MAX_WORK = 2_000_000
MAX_HISTORY_CELLS = 200_000


class _ArithmeticLimit(Exception):
    pass


class _ZeroMessage(Exception):
    pass


def _checked(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise _ArithmeticLimit
    return value


def _multiply(values):
    result = Fraction(1)
    for value in values:
        result = _checked(result * value)
    return result


def _normalize(values):
    total = Fraction(0)
    for value in values:
        total = _checked(total + value)
    if not total:
        raise _ZeroMessage
    return tuple(_checked(v / total) for v in values)


def _parse(model):
    # Same input contract as the oracle; no call into exhaustive inference.
    _keys(model, ("variables", "factors", "query"), ("evidence",))
    raw = model["variables"]
    _require(isinstance(raw, dict) and 0 < len(raw) <= MAX_VARIABLES,
             "expected 1..64 variables")
    domains = {}
    for v, states in raw.items():
        _require(_name(v) and isinstance(states, list)
                 and 0 < len(states) <= MAX_STATES
                 and all(_name(s) for s in states), "invalid variable/domain")
        _require(len(set(states)) == len(states), "duplicate domain state")
        domains[v] = tuple(states)
    _require(prod(map(len, domains.values())) <= MAX_STATES,
             "assignment limit exceeded")
    domains = dict(sorted(domains.items()))
    query = _scope(model["query"], domains)
    evidence = model.get("evidence", {})
    _require(isinstance(evidence, dict), "evidence must be an object")
    for v, s in evidence.items():
        _require(_name(v) and v in domains and _name(s) and s in domains[v],
                 "unknown evidence variable/state")
    raw_factors = model["factors"]
    _require(isinstance(raw_factors, list) and len(raw_factors) <= MAX_FACTORS,
             "expected up to 128 factors")
    factors = []
    for f in raw_factors:
        _keys(f, ("scope", "weights"))
        scope = _scope(f["scope"], domains)
        sizes = tuple(len(domains[v]) for v in scope)
        weights = f["weights"]
        _require(isinstance(weights, list) and len(weights) == prod(sizes),
                 "factor table length mismatch")
        factors.append((scope, tuple(map(_weight, weights))))
    return domains, query, evidence, factors


def _forest(domains, factors):
    # Factor graph, not its variable projection. Distinct factors are nodes.
    parent = {("v", v): ("v", v) for v in domains}

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    acyclic = True
    for i, (scope, _) in enumerate(factors):
        node = ("f", i)
        parent[node] = node
        for v in scope:
            a, b = root(node), root(("v", v))
            if a == b:
                acyclic = False
            else:
                parent[a] = b
    return acyclic


def propagate(model, max_rounds=16):
    """Return deterministic BP diagnostics and singleton estimates.

    Each round updates both directions from the previous snapshot. The entire
    normalized message state is compared for fixed points and exact repeats.
    A failed round is never partially committed.
    """
    if type(max_rounds) is not int or not 1 <= max_rounds <= MAX_ROUNDS:
        raise ModelError("max_rounds must be an integer in 1..64")
    domains, query, evidence, factors = _parse(model)
    neighbors = {v: [] for v in domains}
    for i, (scope, _) in enumerate(factors):
        for v in scope:
            neighbors[v].append(i)
    edges = [(i, v) for i, (scope, _) in enumerate(factors) for v in scope]
    # Conservative per-run limits for small experiments, not runtime promises.
    cells = 2 * sum(len(domains[v]) for _, v in edges)
    work = sum(len(weights) * len(scope)**2 for scope, weights in factors)
    work += sum(len(domains[v]) * (len(ns)+1)**2 for v, ns in neighbors.items())
    if (work * (max_rounds + 1) > MAX_WORK
            or cells * (max_rounds + 1) > MAX_HISTORY_CELLS):
        raise ModelError("propagation work/history limit exceeded")
    indicators = {v: tuple(Fraction(int(v not in evidence or s == evidence[v]))
                           for s in states) for v, states in domains.items()}
    uniform = {v: (Fraction(1, len(states)),) * len(states)
               for v, states in domains.items()}
    vf = {(i, v): uniform[v] for i, v in edges}
    fv = vf.copy()

    def snapshot(a, b):
        return tuple(a[e] for e in edges) + tuple(b[e] for e in edges)

    seen = {snapshot(vf, fv): 0}
    status = "round_limit"
    rounds = 0
    period = None
    failed_round = None
    beliefs = None
    belief_status = "unavailable"
    try:
        if any(not scope and not weights[0] for scope, weights in factors):
            raise _ZeroMessage
        for step in range(1, max_rounds + 1):
            failed_round = step
            next_vf, next_fv = {}, {}
            for i, v in edges:
                next_vf[i, v] = _normalize([
                    _multiply([indicator] + [fv[j, v][k] for j in neighbors[v]
                                             if j != i])
                    for k, indicator in enumerate(indicators[v])
                ])
            for i, (scope, weights) in enumerate(factors):
                sizes = [len(domains[v]) for v in scope]
                for pos, v in enumerate(scope):
                    accum = [Fraction(0)] * sizes[pos]
                    for row, weight in zip(product(*(range(n) for n in sizes)), weights):
                        if weight:
                            term = _multiply([weight] + [
                                vf[i, u][row[j]] for j, u in enumerate(scope)
                                if j != pos])
                            k = row[pos]
                            accum[k] = _checked(accum[k] + term)
                    next_fv[i, v] = _normalize(accum)
            current = snapshot(next_vf, next_fv)
            previous = snapshot(vf, fv)
            vf, fv = next_vf, next_fv
            rounds = step
            failed_round = None
            if current == previous:
                status = "fixed_point"
                break
            if current in seen:
                status = "periodic"
                period = step - seen[current]
                break
            seen[current] = step
        # Check all variable beliefs, even variables outside the query.
        all_beliefs = {}
        try:
            for v in domains:
                all_beliefs[v] = _normalize([
                    _multiply([indicator] + [fv[j, v][k] for j in neighbors[v]])
                    for k, indicator in enumerate(indicators[v])
                ])
        except _ZeroMessage:
            belief_status = "zero_belief"
        except _ArithmeticLimit:
            belief_status = "arithmetic_limit"
        else:
            belief_status = "available"
            beliefs = {v: [{"state": s, "probability": _rational(p)}
                           for s, p in zip(domains[v], all_beliefs[v])]
                       for v in query}
    except _ZeroMessage:
        status = "zero_message"
    except _ArithmeticLimit:
        status = "arithmetic_limit"
    return {"topology": "forest" if _forest(domains, factors) else "cyclic",
            "status": status, "rounds": rounds, "period": period,
            "failed_round": failed_round, "belief_status": belief_status,
            "beliefs": beliefs}
