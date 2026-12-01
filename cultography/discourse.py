"""Fixed-map cellular sheaf diffusion with exact rational Euler steps.

The Euclidean coboundary D maps vertex cochains to edge residuals.
Only free vertex coordinates evolve; pinned vertices retain initial values.
"""
from fractions import Fraction
import re

from .oracle import ModelError, _keys, _name, _require, _rational

MAX_COORDINATES = 64
MAX_EDGES = 64
MAX_ROWS = 128
MAX_STEPS = 64
MAX_BITS = 16384
NUMBER = re.compile(r"-?[0-9]{1,16}(?:/[0-9]{1,16})?")


class _ArithmeticLimit(Exception):
    pass


def _checked(x):
    if max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise _ArithmeticLimit
    return x


def _number(value):
    if type(value) is int:
        _require(abs(value) < 10**16, "integer coefficient out of range")
    else:
        _require(isinstance(value, str) and NUMBER.fullmatch(value),
                 "expected signed integer or rational string")
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ModelError("invalid rational coefficient") from exc


def _format(x):
    return ("-" if x < 0 else "") + _rational(abs(x))


def _sum(values):
    result = Fraction(0)
    for value in values:
        result = _checked(result + value)
    return result


def _dot(a, b):
    return _sum(_checked(x * y) for x, y in zip(a, b) if x and y)


def _vector(raw):
    _require(isinstance(raw, list) and 1 <= len(raw) <= MAX_COORDINATES,
             "invalid vertex vector")
    return tuple(map(_number, raw))


def _matrix(raw, width):
    _require(isinstance(raw, list) and 1 <= len(raw) <= MAX_ROWS,
             "invalid restriction matrix")
    result = []
    for row in raw:
        _require(isinstance(row, list) and len(row) == width,
                 "restriction matrix width mismatch")
        result.append(tuple(map(_number, row)))
    return tuple(result)


def _parse(model):
    _keys(model, ("vertices", "edges", "step", "steps"), ("pinned",))
    raw = model["vertices"]
    _require(isinstance(raw, dict) and 1 <= len(raw) <= MAX_COORDINATES
             and all(_name(v) for v in raw), "invalid vertices")
    vertices = {v: _vector(raw[v]) for v in sorted(raw)}
    offsets = {}
    x = []
    for v, vector in vertices.items():
        offsets[v] = slice(len(x), len(x) + len(vector))
        x.extend(vector)
    _require(len(x) <= MAX_COORDINATES, "vertex coordinate limit exceeded")
    pinned = model.get("pinned", [])
    _require(isinstance(pinned, list) and all(_name(v) and v in vertices for v in pinned),
             "unknown pinned vertex")
    _require(len(set(pinned)) == len(pinned), "duplicate pinned vertex")
    free = tuple(i for v, span in offsets.items() if v not in pinned
                 for i in range(span.start, span.stop))
    raw_edges = model["edges"]
    _require(isinstance(raw_edges, list) and len(raw_edges) <= MAX_EDGES,
             "edge limit exceeded")
    rows, edges = [], []
    names = set()
    for edge in raw_edges:
        _keys(edge, ("id", "tail", "head", "tail_map", "head_map"))
        name, tail, head = edge["id"], edge["tail"], edge["head"]
        _require(_name(name) and name not in names, "duplicate/invalid edge id")
        _require(_name(tail) and _name(head) and tail in vertices and head in vertices
                 and tail != head, "invalid edge endpoints (self loops unsupported)")
        names.add(name)
        a = _matrix(edge["tail_map"], len(vertices[tail]))
        b = _matrix(edge["head_map"], len(vertices[head]))
        _require(len(a) == len(b), "edge stalk dimensions differ")
        start = len(rows)
        for ar, br in zip(a, b):
            row = [Fraction(0)] * len(x)
            row[offsets[tail]] = [-v for v in ar]
            row[offsets[head]] = br
            rows.append(tuple(row))
        _require(len(rows) <= MAX_ROWS, "edge coordinate limit exceeded")
        edges.append((name, tail, head, a, b, slice(start, len(rows))))
    step = _number(model["step"])
    _require(step > 0, "step must be positive")
    steps = model["steps"]
    _require(type(steps) is int and 0 <= steps <= MAX_STEPS,
             "steps must be integer in 0..64")
    return tuple(x), offsets, free, tuple(rows), edges, step, steps


def diffuse(model):
    """Return complete committed trajectory, endpoint expressions and diagnostics."""
    x, offsets, free, rows, edges, step, steps = _parse(model)
    columns = tuple(zip(*rows)) if rows else ((),) * len(x)

    def measure(state):
        residual = tuple(_dot(row, state) for row in rows)
        gradient = tuple(_dot(col, residual) for col in columns)
        energy = _checked(_sum(_checked(r*r) for r in residual) / 2)
        norm = _sum(_checked(gradient[i]**2) for i in free)
        return residual, gradient, energy, norm

    def snapshot(tick, state, metrics):
        _, _, energy, norm = metrics
        return {"tick": tick, "opinions": {
                    v: [_format(p) for p in state[span]] for v, span in offsets.items()},
                "energy": _format(energy), "free_gradient_squared": _format(norm),
                "global_section": energy == 0, "stationary": norm == 0}

    def expressions(state, residual):
        result = {}
        for name, tail, head, a, b, span in edges:
            result[name] = {
                "tail": [_format(_dot(row, state[offsets[tail]])) for row in a],
                "head": [_format(_dot(row, state[offsets[head]])) for row in b],
                "residual": [_format(r) for r in residual[span]]}
        return result

    try:
        trace = _sum(_checked(row[i]**2) for row in rows for i in free)
        _require(_checked(step * trace) <= 1,
                 "unsafe step: step * free Laplacian trace must be <= 1")
        metrics = measure(x)
        endpoint = expressions(x, metrics[0])
        history = [snapshot(0, x, metrics)]
    except _ArithmeticLimit as exc:
        raise ModelError("initial sheaf arithmetic limit exceeded") from exc
    failed_tick = None
    status = "stationary" if not metrics[3] else "step_limit"
    for tick in range(1, steps + 1):
        if status == "stationary":
            break
        try:
            next_x = list(x)
            for i in free:
                next_x[i] = _checked(x[i] - _checked(step * metrics[1][i]))
            next_x = tuple(next_x)
            next_metrics = measure(next_x)
            next_endpoint = expressions(next_x, next_metrics[0])
            next_snapshot = snapshot(tick, next_x, next_metrics)
        except _ArithmeticLimit:
            status = "arithmetic_limit"
            failed_tick = tick
            break
        if next_metrics[2] >= metrics[2]:
            raise ArithmeticError("nonstationary safe step failed strict energy descent")
        x, metrics, endpoint = next_x, next_metrics, next_endpoint
        history.append(next_snapshot)
        if not metrics[3]:
            status = "stationary"
    return {"status": status, "steps_completed": len(history)-1,
            "failed_tick": failed_tick, "free_laplacian_trace": _format(trace),
            "history": history, "expressions": endpoint}
