"""Deterministic scalar opinion/expression dynamics on an adaptive graph.

Communities are connected components, not inferred real-world social groups.
"""
from fractions import Fraction
from itertools import combinations

from .discourse import _number, _format, _checked, _sum, _ArithmeticLimit
from .oracle import ModelError, _keys, _require, _name

MAX_NODES = 16
MAX_TICKS = 24
MAX_VARIANTS = 8
ZERO = Fraction(0)
ONE = Fraction(1)


def _unit(raw, label):
    value = _number(raw)
    _require(0 <= value <= 1, label + " must be in [0,1]")
    return value


def _opinion(raw):
    value = _number(raw)
    _require(-1 <= value <= 1, "opinions and expressions must be in [-1,1]")
    return value


def _edges(raw, names):
    _require(isinstance(raw, list) and len(raw) <= len(names)*(len(names)-1)//2,
             "invalid edge list")
    result = set()
    for edge in raw:
        _require(isinstance(edge, list) and len(edge) == 2
                 and all(_name(v) and v in names for v in edge)
                 and edge[0] != edge[1], "invalid undirected edge")
        pair = tuple(sorted(edge))
        _require(pair not in result, "duplicate undirected edge")
        result.add(pair)
    return frozenset(result)


def _parse(model):
    _keys(model, ("kind", "agents", "edges", "steps", "private_rate",
                  "anchor_rate", "social_rate", "join", "leave", "basis"),
          ("allowed_edges", "rewire"))
    _require(model["kind"] == "population", "expected population experiment")
    agents = model["agents"]
    _require(isinstance(agents, dict) and 1 <= len(agents) <= MAX_NODES
             and all(_name(v) for v in agents), "invalid population")
    private, public, pinned = {}, {}, set()
    for v in sorted(agents):
        agent = agents[v]
        _keys(agent, ("private", "public"), ("pinned",))
        private[v] = _opinion(agent["private"])
        public[v] = _opinion(agent["public"])
        flag = agent.get("pinned", False)
        _require(type(flag) is bool, "pinned must be boolean")
        if flag:
            pinned.add(v)
    names = tuple(private)
    links = _edges(model["edges"], names)
    allowed = (_edges(model["allowed_edges"], names) if "allowed_edges" in model
               else frozenset(combinations(names, 2)))
    _require(links <= allowed, "initial edges must be allowed")
    a = _unit(model["private_rate"], "private_rate")
    b = _unit(model["anchor_rate"], "anchor_rate")
    c = _unit(model["social_rate"], "social_rate")
    _require(b+c <= ONE, "anchor_rate + social_rate must be <= 1")
    join, leave = _number(model["join"]), _number(model["leave"])
    _require(0 <= join <= leave <= 2, "require 0 <= join <= leave <= 2")
    basis = model["basis"]
    _require(basis in ("private", "public"), "basis must be private or public")
    rewire = model.get("rewire", True)
    _require(type(rewire) is bool, "rewire must be boolean")
    steps = model["steps"]
    _require(type(steps) is int and 0 <= steps <= MAX_TICKS,
             "steps must be integer in 0..24")
    return private, public, pinned, links, allowed, a, b, c, join, leave, basis, rewire, steps


def _neighbors(names, links):
    result = {v: [] for v in names}
    for u, v in sorted(links):
        result[u].append(v)
        result[v].append(u)
    return result


def _components(names, links):
    neighbors = _neighbors(names, links)
    seen, result = set(), []
    for v in names:
        if v in seen:
            continue
        pending, members = [v], []
        seen.add(v)
        while pending:
            u = pending.pop()
            members.append(u)
            for w in neighbors[u]:
                if w not in seen:
                    seen.add(w)
                    pending.append(w)
        result.append(tuple(sorted(members)))
    return tuple(result)


def _mean(values):
    values = tuple(values)
    return _checked(_sum(values) / len(values))


def _sq(value):
    return _checked(value * value)


def _pair_disagreement(values, pairs):
    pairs = tuple(pairs)
    if not pairs:
        return None
    return _format(_mean(_sq(_checked(values[u]-values[v])) for u, v in pairs))


def _variance(values, components):
    center = _mean(values.values())
    within = between = ZERO
    for component in components:
        mean = _mean(values[v] for v in component)
        within = _checked(within + _sum(_sq(_checked(values[v]-mean)) for v in component))
        between = _checked(between + _checked(len(component)*_sq(_checked(mean-center))))
    within = _checked(within / len(values))
    between = _checked(between / len(values))
    total = _mean(_sq(_checked(v-center)) for v in values.values())
    if _checked(within+between) != total:
        raise ArithmeticError("variance decomposition mismatch")
    return {"mean": _format(center), "total": _format(total),
            "within": _format(within), "between": _format(between)}


def _transitions(before, after):
    # Set intersection, not persistent arbitrary community labels.
    splits, merges = [], []
    for old in before:
        targets = [list(new) for new in after if set(old).intersection(new)]
        if len(targets) > 1:
            splits.append({"before": list(old), "after": targets})
    for new in after:
        sources = [list(old) for old in before if set(new).intersection(old)]
        if len(sources) > 1:
            merges.append({"before": sources, "after": list(new)})
    return splits, merges


def _snapshot(tick, private, public, links, previous_links, previous_components):
    names = tuple(private)
    components = _components(names, links)
    splits, merges = _transitions(previous_components, components)
    all_pairs = tuple(combinations(names, 2))
    return {
        "tick": tick, "private": {v: _format(x) for v, x in private.items()},
        "public": {v: _format(x) for v, x in public.items()},
        "edges": [list(e) for e in sorted(links)],
        "added_edges": [list(e) for e in sorted(links-previous_links)],
        "removed_edges": [list(e) for e in sorted(previous_links-links)],
        "components": [list(c) for c in components],
        "component_count": len(components), "largest_component": max(map(len, components)),
        "splits": splits, "merges": merges,
        "private_variance": _variance(private, components),
        "public_variance": _variance(public, components),
        "private_pair_disagreement": _pair_disagreement(private, all_pairs),
        "public_pair_disagreement": _pair_disagreement(public, all_pairs),
        "private_edge_disagreement": _pair_disagreement(private, sorted(links)),
        "public_edge_disagreement": _pair_disagreement(public, sorted(links)),
        "expression_gap": _format(_mean(_sq(_checked(private[v]-public[v])) for v in names)),
    }


def _population(model):
    (private, public, pinned, links, allowed, a, b, c,
     join, leave, basis, rewire, steps) = _parse(model)
    names = tuple(private)

    def state(x, y, edges):
        return tuple(x.values()), tuple(y.values()), edges

    try:
        history = [_snapshot(0, private, public, links, links, _components(names, links))]
    except _ArithmeticLimit as exc:
        raise ModelError("initial population arithmetic limit exceeded") from exc
    seen = {state(private, public, links): 0}
    status, failed_tick, period = "step_limit", None, None
    for tick in range(1, steps+1):
        try:
            neighbors = _neighbors(names, links)
            mean = {v: _mean(public[w] for w in neighbors[v]) if neighbors[v]
                    else public[v] for v in names}
            # Isolates do not change private opinions due to their own expression.
            next_private = {v: private[v] if v in pinned or not neighbors[v] else
                            _checked(_checked((ONE-a)*private[v]) + _checked(a*mean[v]))
                            for v in names}
            next_public = {v: _checked(_checked((ONE-b-c)*public[v]) +
                                       _checked(b*next_private[v]) + _checked(c*mean[v]))
                           for v in names}
            observed = next_private if basis == "private" else next_public
            if rewire:
                next_links = frozenset(
                    (u, v) for u, v in sorted(allowed)
                    if abs(_checked(observed[u]-observed[v])) <=
                    (leave if (u, v) in links else join))
            else:
                next_links = links
            snap = _snapshot(tick, next_private, next_public, next_links, links,
                             _components(names, links))
        except _ArithmeticLimit:
            status, failed_tick = "arithmetic_limit", tick
            break
        current = state(next_private, next_public, next_links)
        previous = state(private, public, links)
        private, public, links = next_private, next_public, next_links
        history.append(snap)
        if current == previous:
            status = "fixed_point"
            break
        if current in seen:
            status, period = "periodic", tick-seen[current]
            break
        seen[current] = tick
    return {"kind": "population", "status": status, "period": period,
            "steps_completed": len(history)-1, "failed_tick": failed_tick,
            "history": history}


def evolve(model):
    """Run a population or an explicit bounded, one-base sensitivity sweep."""
    _require(isinstance(model, dict), "expected experiment object")
    if model.get("kind") == "population":
        return _population(model)
    _require(model.get("kind") == "sweep", "kind must be population or sweep")
    _keys(model, ("kind", "base", "variants"))
    base = model["base"]
    _parse(base)
    variants = model["variants"]
    _require(isinstance(variants, list) and 1 <= len(variants) <= MAX_VARIANTS,
             "expected 1..8 sweep variants")
    permitted = {"private_rate", "anchor_rate", "social_rate", "join", "leave",
                 "basis", "rewire"}
    ids, parsed = set(), []
    # Validate every variant before running any trajectory.
    for variant in variants:
        _keys(variant, ("id", "overrides"))
        name, overrides = variant["id"], variant["overrides"]
        _require(_name(name) and name not in ids, "invalid/duplicate variant id")
        _require(isinstance(overrides, dict) and set(overrides) <= permitted,
                 "invalid sweep override")
        ids.add(name)
        candidate = {**base, **overrides}
        _parse(candidate)
        parsed.append((name, candidate))
    return {"kind": "sweep", "runs": [
        {"id": name, "result": _population(candidate)} for name, candidate in parsed]}
