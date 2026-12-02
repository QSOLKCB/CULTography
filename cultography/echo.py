"""Exact cycle transport and repeated-evidence experiments (distinct models)."""
from fractions import Fraction
from collections import deque

from .discourse import (_parse as parse_discourse, _number, _format, _checked,
                        _sum, _dot, _ArithmeticLimit)
from .oracle import ModelError, _keys, _require, _name

ZERO = Fraction(0)
ONE = Fraction(1)
MAX_NODES = 16
MAX_LINKS = 32
MAX_DIM = 8
MAX_EVENTS = 16
MAX_TICKS = 12
MAX_COPIES = 256


def _eye(n):
    return tuple(tuple(Fraction(int(i == j)) for j in range(n)) for i in range(n))


def _multiply(a, b):
    return tuple(tuple(_dot(row, col) for col in zip(*b)) for row in a)


def _rref(rows, width):
    a = [list(row) for row in rows]
    rank = 0
    for j in range(width):
        pivot = next((i for i in range(rank, len(a)) if a[i][j]), None)
        if pivot is None:
            continue
        a[pivot], a[rank] = a[rank], a[pivot]
        value = a[rank][j]
        a[rank] = [_checked(v / value) for v in a[rank]]
        for i in range(len(a)):
            if i != rank and a[i][j]:
                scale = a[i][j]
                a[i] = [_checked(v - _checked(scale*w))
                        for v, w in zip(a[i], a[rank])]
        rank += 1
    return a, rank


def _inverse(a):
    n = len(a)
    rows, rank = _rref([r + s for r, s in zip(a, _eye(n))], n)
    _require(rank == n, "singular restriction map: transport undefined")
    return tuple(tuple(row[n:]) for row in rows)


def _matrix_out(a):
    return [[_format(v) for v in row] for row in a]


def _holonomy(model):
    _keys(model, ("kind", "vertices", "edges"))
    x, offsets, _, coboundary, edges, _, _ = parse_discourse({
        "vertices": model["vertices"], "edges": model["edges"], "step": 1, "steps": 0})
    _require(len(offsets) <= MAX_NODES and len(edges) <= MAX_LINKS,
             "holonomy graph limit exceeded")
    dims = {v: s.stop-s.start for v, s in offsets.items()}
    _require(all(n <= MAX_DIM for n in dims.values()), "holonomy dimension limit exceeded")
    adjacency = {v: [] for v in offsets}
    transports = {}
    for name, tail, head, a, b, _ in sorted(edges):
        n = dims[tail]
        _require(dims[head] == n == len(a) == len(b),
                 "holonomy requires equal-dimensional square restrictions")
        ia, ib = _inverse(a), _inverse(b)
        forward, reverse = _multiply(ib, a), _multiply(ia, b)
        transports[name] = (tail, head, forward, reverse)
        adjacency[tail].append((name, head, forward, 1))
        adjacency[head].append((name, tail, reverse, -1))

    tree_edges = set()
    root_of, paths, to_vertex, to_root = {}, {}, {}, {}
    components = []
    for root in offsets:
        if root in root_of:
            continue
        n = dims[root]
        root_of[root] = root
        paths[root] = []
        to_vertex[root] = to_root[root] = _eye(n)
        queue = deque([root])
        members = []
        while queue:
            u = queue.popleft()
            members.append(u)
            for name, v, transport, direction in adjacency[u]:
                if v in root_of:
                    continue
                root_of[v] = root
                tree_edges.add(name)
                paths[v] = paths[u] + [(name, direction)]
                to_vertex[v] = _multiply(transport, to_vertex[u])
                inverse_transport = transports[name][3 if direction == 1 else 2]
                to_root[v] = _multiply(to_root[u], inverse_transport)
                queue.append(v)
        components.append((root, sorted(members)))

    results = []
    for root, members in components:
        n = dims[root]
        identity = _eye(n)
        constraints, cycles = [], []
        probe = x[offsets[root]]
        for name, (tail, head, forward, _) in transports.items():
            if name in tree_edges or root_of[tail] != root:
                continue
            h = _multiply(to_root[head], _multiply(forward, to_vertex[tail]))
            delta = tuple(tuple(_checked(v-w) for v, w in zip(a, b))
                          for a, b in zip(h, identity))
            constraints.extend(delta)
            returned = tuple(_dot(row, probe) for row in h)
            walk = paths[tail] + [(name, 1)] + [
                (eid, -direction) for eid, direction in reversed(paths[head])]
            _, rank = _rref(delta, n)
            cycles.append({
                "edge": name, "walk": [{"edge": eid, "direction": direction}
                                       for eid, direction in walk],
                "transport": _matrix_out(h), "identity": h == identity,
                "fixed_dimension": n-rank,
                "probe_return": [_format(v) for v in returned],
                "probe_fixed": returned == probe,
                "probe_delta_squared": _format(_sum(
                    _checked(_checked(a-b)**2) for a, b in zip(returned, probe))),
            })
        _, rank = _rref(constraints, n)
        results.append({"root": root, "vertices": members, "dimension": n,
                        "tree_edges": sorted(eid for eid in tree_edges
                                             if root_of[transports[eid][0]] == root),
                        "cycles": cycles, "flat": all(c["identity"] for c in cycles),
                        "common_fixed_dimension": n-rank})
    _, rank = _rref(coboundary, len(x))
    section_dimension = len(x)-rank
    if section_dimension != sum(c["common_fixed_dimension"] for c in results):
        raise ArithmeticError("cycle and coboundary dimensions disagree")
    return {"kind": "holonomy", "status": "complete", "components": results,
            "cycle_rank": sum(len(c["cycles"]) for c in results),
            "global_section_dimension": section_dimension,
            "coboundary_rank": rank}


def _positive(raw):
    x = _number(raw)
    _require(x > 0, "prior odds and likelihood ratios must be positive")
    return x


def _evidence_parse(model):
    _keys(model, ("kind", "nodes", "links", "events", "steps"))
    nodes = model["nodes"]
    _require(isinstance(nodes, dict) and 1 <= len(nodes) <= MAX_NODES
             and all(_name(v) for v in nodes), "invalid evidence nodes")
    prior = {v: _positive(nodes[v]) for v in sorted(nodes)}
    links = model["links"]
    _require(isinstance(links, list) and len(links) <= MAX_LINKS, "invalid links")
    outgoing = {v: [] for v in prior}
    seen = set()
    for link in links:
        _require(isinstance(link, list) and len(link) == 2
                 and all(_name(v) and v in prior for v in link)
                 and link[0] != link[1], "invalid directed link")
        pair = tuple(link)
        _require(pair not in seen, "duplicate directed link")
        seen.add(pair)
        outgoing[link[0]].append(link[1])
    for targets in outgoing.values():
        targets.sort()
    raw_events = model["events"]
    _require(isinstance(raw_events, list) and 1 <= len(raw_events) <= MAX_EVENTS,
             "invalid evidence events")
    ratios, seeds = {}, {}
    for event in raw_events:
        _keys(event, ("id", "likelihood_ratio", "seeds"))
        eid, origins = event["id"], event["seeds"]
        _require(_name(eid) and eid not in ratios, "invalid/duplicate evidence id")
        _require(isinstance(origins, list) and origins
                 and all(_name(v) and v in prior for v in origins)
                 and len(set(origins)) == len(origins), "invalid/duplicate seed")
        ratios[eid] = _positive(event["likelihood_ratio"])
        seeds[eid] = tuple(origins)
    steps = model["steps"]
    _require(type(steps) is int and 0 <= steps <= MAX_TICKS, "steps must be integer in 0..12")
    return prior, outgoing, dict(sorted(ratios.items())), seeds, steps


class _CopyLimit(Exception):
    pass


def _power(base, exponent):
    value = ONE
    while exponent:
        if exponent & 1:
            value = _checked(value * base)
        exponent >>= 1
        if exponent:
            base = _checked(base * base)
    return value


def _posterior(odds):
    return _checked(odds / _checked(ONE + odds))


def _evidence(model):
    prior, outgoing, ratios, seeds, steps = _evidence_parse(model)
    counts = {v: {eid: int(v in seeds[eid]) for eid in ratios} for v in prior}
    frontier = {v: row.copy() for v, row in counts.items()}

    def snapshot(tick, cumulative, arrivals):
        nodes = {}
        for v in prior:
            naive = dedup = prior[v]
            for eid, ratio in ratios.items():
                count = cumulative[v][eid]
                if count:
                    naive = _checked(naive * _power(ratio, count))
                    dedup = _checked(dedup * ratio)
            p, q = _posterior(naive), _posterior(dedup)
            nodes[v] = {
                "counts": cumulative[v].copy(), "arrivals": arrivals[v].copy(),
                "unique_events": [eid for eid, count in cumulative[v].items() if count],
                "duplicate_count": sum(max(0, n-1) for n in cumulative[v].values()),
                "naive_odds": _format(naive), "deduplicated_odds": _format(dedup),
                "naive_posterior": _format(p), "deduplicated_posterior": _format(q),
                "absolute_error": _format(abs(_checked(p-q))),
            }
        return {"tick": tick, "nodes": nodes}

    try:
        history = [snapshot(0, counts, frontier)]
    except _ArithmeticLimit as exc:
        raise ModelError("initial evidence arithmetic limit exceeded") from exc
    failed_tick = None
    status = "step_limit"
    for tick in range(1, steps+1):
        arrivals = {v: dict.fromkeys(ratios, 0) for v in prior}
        try:
            for u, targets in outgoing.items():
                for v in targets:
                    for eid, copies in frontier[u].items():
                        arrivals[v][eid] += copies
            if not any(n for row in arrivals.values() for n in row.values()):
                status = "quiescent"
                break
            updated = {v: {eid: counts[v][eid] + arrivals[v][eid] for eid in ratios}
                       for v in prior}
            if any(n > MAX_COPIES for row in updated.values() for n in row.values()):
                raise _CopyLimit
            snap = snapshot(tick, updated, arrivals)
        except (_CopyLimit, _ArithmeticLimit) as exc:
            status = "copy_limit" if isinstance(exc, _CopyLimit) else "arithmetic_limit"
            failed_tick = tick
            break
        counts, frontier = updated, arrivals
        history.append(snap)
    return {"kind": "evidence", "status": status, "steps_completed": len(history)-1,
            "failed_tick": failed_tick, "history": history}


def investigate(model):
    """Dispatch a single bounded experiment; no conflation of transport and evidence."""
    _require(isinstance(model, dict), "expected experiment object")
    if model.get("kind") == "holonomy":
        try:
            return _holonomy(model)
        except _ArithmeticLimit:
            return {"kind": "holonomy", "status": "arithmetic_limit",
                    "components": None, "cycle_rank": None,
                    "global_section_dimension": None, "coboundary_rank": None}
    if model.get("kind") == "evidence":
        return _evidence(model)
    raise ModelError("kind must be holonomy or evidence")
