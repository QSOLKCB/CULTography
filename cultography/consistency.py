"""Exact finite probability marginal extension via bounded basis enumeration.

No floating point, no solver dependencies, no inference from convergence.
A probability polytope is bounded; if nonempty it has vertices, and if
non-singleton it has at least two distinct vertices.
"""
from fractions import Fraction
from itertools import combinations, product
from math import comb, prod

from .oracle import ModelError, _keys, _name, _require, _scope, _weight, _rational

MAX_ASSIGNMENTS = 16
MAX_VARIABLES = 16
MAX_CONTEXTS = 16
MAX_ROWS = 128
MAX_BASES = 4096


def _parse(model):
    _keys(model, ("variables", "contexts"), ("max_bases",))
    raw = model["variables"]
    _require(isinstance(raw, dict) and 1 <= len(raw) <= MAX_VARIABLES
             and all(_name(v) for v in raw), "invalid variables")
    domains = {}
    for v in sorted(raw):
        states = raw[v]
        _require(isinstance(states, list) and 1 <= len(states) <= MAX_ASSIGNMENTS
                 and all(_name(s) for s in states), "invalid domain")
        _require(len(set(states)) == len(states), "duplicate domain state")
        domains[v] = tuple(states)
    _require(prod(map(len, domains.values())) <= MAX_ASSIGNMENTS,
             "joint assignment limit exceeded")
    raw_contexts = model["contexts"]
    _require(isinstance(raw_contexts, list) and 1 <= len(raw_contexts) <= MAX_CONTEXTS,
             "invalid contexts")
    contexts, ids, covered = [], set(), set()
    for context in raw_contexts:
        _keys(context, ("id", "scope", "probabilities"))
        name = context["id"]
        _require(_name(name) and name not in ids, "invalid/duplicate context id")
        ids.add(name)
        scope = _scope(context["scope"], domains)
        covered.update(scope)
        raw_probs = context["probabilities"]
        _require(isinstance(raw_probs, list)
                 and len(raw_probs) == prod(len(domains[v]) for v in scope),
                 "context table length mismatch")
        probabilities = tuple(map(_weight, raw_probs))
        _require(sum(probabilities, Fraction(0)) == 1,
                 "context must be exactly normalized")
        table = dict(zip(product(*(domains[v] for v in scope)), probabilities))
        contexts.append((name, scope, table))
    _require(covered == set(domains), "contexts must cover all variables")
    _require(1 + sum(len(t) for _, _, t in contexts) <= MAX_ROWS,
             "constraint row limit exceeded")
    budget = model.get("max_bases", MAX_BASES)
    _require(type(budget) is int and 0 <= budget <= MAX_BASES,
             "max_bases must be an integer in 0..4096")
    return domains, contexts, budget


def _project(state, scope, target):
    return tuple(state[scope.index(v)] for v in target)


def _marginal(scope, table, target):
    result = {}
    for state, probability in table.items():
        key = _project(state, scope, target)
        result[key] = result.get(key, Fraction(0)) + probability
    return result


def _overlap_conflicts(domains, contexts):
    conflicts = []
    for (left, ls, lt), (right, rs, rt) in combinations(contexts, 2):
        overlap = tuple(v for v in domains if v in ls and v in rs)
        a, b = _marginal(ls, lt, overlap), _marginal(rs, rt, overlap)
        for state in product(*(domains[v] for v in overlap)):
            if a[state] != b[state]:
                conflicts.append({"left": left, "right": right,
                                  "scope": list(overlap), "states": list(state),
                                  "left_probability": _rational(a[state]),
                                  "right_probability": _rational(b[state])})
    return conflicts


def _reduce(rows, width):
    """Reduced row echelon form of an augmented matrix, pivoting leftmost."""
    matrix = [list(map(Fraction, row)) for row in rows]
    rank = 0
    for col in range(width):
        pivot = next((i for i in range(rank, len(matrix)) if matrix[i][col]), None)
        if pivot is None:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        scale = matrix[rank][col]
        matrix[rank] = [x / scale for x in matrix[rank]]
        for i, row in enumerate(matrix):
            if i != rank and row[col]:
                scale = row[col]
                matrix[i] = [x - scale*y for x, y in zip(row, matrix[rank])]
        rank += 1
    inconsistent = any(row[-1] for row in matrix[rank:])
    return matrix[:rank], rank, inconsistent


def _basis_solution(rows, basis, width):
    """Solve independent equality rows on a selected column basis."""
    rank = len(rows)
    square = [[row[i] for i in basis] + [row[-1]] for row in rows]
    reduced, actual_rank, inconsistent = _reduce(square, rank)
    if inconsistent or actual_rank != rank:
        return None
    values = [row[-1] for row in reduced]
    if any(value < 0 for value in values):
        return None
    result = [Fraction(0)] * width
    for i, value in zip(basis, values):
        result[i] = value
    return tuple(result)


def audit(model):
    """Classify extensions of normalized local marginals, with exact witnesses.

    A search budget is never interpreted as proof of impossibility/uniqueness.
    """
    domains, contexts, budget = _parse(model)
    names = tuple(domains)
    assignments = tuple(product(*domains.values()))
    conflicts = _overlap_conflicts(domains, contexts)
    result = {"variables": list(names), "assignments": len(assignments),
              "local_compatible": not conflicts, "overlap_conflicts": conflicts,
              "status": "inconclusive", "reason": None,
              "support_assignments": None, "rank": None, "basis_count": None,
              "bases_checked": 0, "search_exhausted": False, "witnesses": []}
    if conflicts:
        result.update(status="local_inconsistent", reason="overlap_mismatch")
        return result

    # Any assignment projecting to a zero-probability cell must have mass zero.
    support = [i for i, state in enumerate(assignments)
               if all(table[_project(state, names, scope)] != 0
                      for _, scope, table in contexts)]
    width = len(support)
    result["support_assignments"] = width
    if not width:
        result.update(status="globally_infeasible", reason="empty_support")
        return result

    rows = [[1] * width + [Fraction(1)]]
    for _, scope, table in contexts:
        projected = [_project(assignments[i], names, scope) for i in support]
        for state, probability in table.items():
            rows.append([int(s == state) for s in projected] + [probability])
    reduced, rank, inconsistent = _reduce(rows, width)
    result["rank"] = rank
    if inconsistent:
        result.update(status="globally_infeasible", reason="inconsistent_equalities")
        return result

    total = comb(width, rank)
    result["basis_count"] = total
    seen = set()
    for basis in combinations(range(width), rank):
        if result["bases_checked"] >= budget:
            break
        result["bases_checked"] += 1
        candidate = _basis_solution(reduced, basis, width)
        if candidate is None or candidate in seen:
            continue
        # Independent check against unreduced equations, including normalization.
        if any(sum((a*x for a, x in zip(row[:-1], candidate)), Fraction(0)) != row[-1]
               for row in rows):
            raise ArithmeticError("basis witness failed original constraints")
        seen.add(candidate)
        full = dict(zip(support, candidate))
        result["witnesses"].append([
            {"states": list(state), "probability": _rational(full.get(i, Fraction(0)))}
            for i, state in enumerate(assignments)])
        if len(seen) == 2:
            result.update(status="nonunique", reason="distinct_feasible_witnesses",
                          search_exhausted=result["bases_checked"] == total)
            return result
    result["search_exhausted"] = result["bases_checked"] == total
    if result["search_exhausted"]:
        result.update(status="unique" if seen else "globally_infeasible",
                      reason="exhaustive_basis_search")
    else:
        result["reason"] = "basis_budget"
    return result
