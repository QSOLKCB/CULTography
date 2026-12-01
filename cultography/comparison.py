"""Compare BP singleton beliefs against independent exhaustive joint inference."""
from fractions import Fraction

from .bp import propagate
from .oracle import infer, _rational


def _integer(text):
    # Oracle result components may exceed the decimal conversion guard.
    value = 0
    for start in range(0, len(text), 9):
        chunk = text[start:start+9]
        value = value * 10**len(chunk) + int(chunk)
    return value


def _fraction(text):
    numerator, sep, denominator = text.partition("/")
    return Fraction(_integer(numerator), _integer(denominator) if sep else 1)


def compare(model, max_rounds=16):
    bp = propagate(model, max_rounds)
    exact = infer(model)
    result = {"propagation": bp, "oracle": exact, "comparison": None,
              "agreement": "undefined"}
    if exact["status"] != "ok":
        result["agreement"] = "no_exact_distribution"
        return result
    if bp["beliefs"] is None:
        return result
    if not model["query"]:
        result["agreement"] = "no_query"
        return result
    marginals = {v: {s: Fraction(0) for s in model["variables"][v]}
                 for v in model["query"]}
    for row in exact["marginal"]:
        p = _fraction(row["probability"])
        for v, s in zip(model["query"], row["states"]):
            marginals[v][s] += p
    rows = {}
    matches = True
    for v, dist in marginals.items():
        tv = sum((abs(_fraction(row["probability"]) - dist[row["state"]])
                  for row in bp["beliefs"][v]), Fraction(0)) / 2
        matches = matches and tv == 0
        rows[v] = {"exact": [{"state": s, "probability": _rational(p)}
                             for s, p in dist.items()],
                   "total_variation": _rational(tv)}
    result["comparison"] = rows
    result["agreement"] = "match" if matches else "mismatch"
    return result
