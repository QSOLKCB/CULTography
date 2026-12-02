"""Adaptive linear discourse maps using exact alternating block descent.

All state is synthetic. Map changes measure expression adaptation, not intent.
"""
from fractions import Fraction

from .discourse import (_parse as parse_discourse, _number, _format, _checked,
                        _sum, _dot, _ArithmeticLimit)
from .oracle import ModelError, _keys, _require

MAX_MAP_COEFFICIENTS = 256
MAX_TICKS = 32
ZERO = Fraction(0)


def _square_sum(values):
    return _sum(_checked(v * v) for v in values)


def _parse(model):
    _keys(model, ("vertices", "edges", "opinion_step", "map_step", "steps"),
          ("pinned", "regularization"))
    steps = model["steps"]
    _require(type(steps) is int and 0 <= steps <= MAX_TICKS,
             "steps must be integer in 0..32")
    opinion_step = _number(model["opinion_step"])
    map_step = _number(model["map_step"])
    penalty = _number(model.get("regularization", 0))
    _require(opinion_step >= 0 and map_step >= 0 and penalty >= 0,
             "step sizes and regularization must be nonnegative")
    _require(isinstance(model["edges"], list), "edges must be an array")
    raw_edges, movable = [], []
    for edge in model["edges"]:
        _keys(edge, ("id", "tail", "head", "tail_map", "head_map"),
              ("adapt_tail", "adapt_head"))
        flags = tuple(edge.get(k, True) for k in ("adapt_tail", "adapt_head"))
        _require(all(type(flag) is bool for flag in flags), "adapt flags must be boolean")
        movable.append(tuple(flag and bool(map_step) for flag in flags))
        raw_edges.append({k: v for k, v in edge.items()
                          if k not in ("adapt_tail", "adapt_head")})
    x, offsets, free, _, edges, _, _ = parse_discourse({
        "vertices": model["vertices"], "edges": raw_edges,
        "pinned": model.get("pinned", []), "step": 1, "steps": steps})
    maps = tuple((a, b) for _, _, _, a, b, _ in edges)
    _require(sum(len(row) for pair in maps for matrix in pair for row in matrix)
             <= MAX_MAP_COEFFICIENTS, "map coefficient limit exceeded")
    free = frozenset(free if opinion_step else ())
    return x, offsets, free, edges, maps, tuple(movable), opinion_step, map_step, penalty, steps


def _measure(x, maps, initial, offsets, free, edges, movable, penalty):
    """Compute objective, block gradients and block trace bounds."""
    gx = [ZERO] * len(x)
    gm, expressions = [], {}
    residuals, map_deltas, all_coefficients = [], [], []
    xt, mt = ZERO, ZERO
    for i, (name, tail, head, _, _, _) in enumerate(edges):
        spans = (offsets[tail], offsets[head])
        opinions = tuple(x[s] for s in spans)
        a, b = maps[i]
        left = tuple(_dot(row, opinions[0]) for row in a)
        right = tuple(_dot(row, opinions[1]) for row in b)
        residual = tuple(_checked(v-u) for u, v in zip(left, right))
        residuals.extend(residual)
        expressions[name] = {"tail": left, "head": right, "residual": residual}
        pair_grad = []
        for side, (span, matrix, sign) in enumerate(zip(spans, (a, b), (-1, 1))):
            matrix_grad = []
            for j, row in enumerate(matrix):
                row_grad = []
                for k, coefficient in enumerate(row):
                    index = span.start + k
                    all_coefficients.append(coefficient)
                    delta = _checked(coefficient - initial[i][side][j][k])
                    map_deltas.append(delta)
                    if index in free:
                        gx[index] = _checked(gx[index] +
                                             _checked(sign * residual[j] * coefficient))
                        xt = _checked(xt + _checked(coefficient**2))
                    if movable[i][side]:
                        grad = _checked(_checked(sign * residual[j] * x[index]) +
                                        _checked(penalty * delta))
                        mt = _checked(mt + _checked(x[index]**2) + penalty)
                    else:
                        grad = ZERO
                    row_grad.append(grad)
                matrix_grad.append(tuple(row_grad))
            pair_grad.append(tuple(matrix_grad))
        gm.append(tuple(pair_grad))
    energy = _checked(_square_sum(residuals) / 2)
    drift = _square_sum(map_deltas)
    regularizer = _checked(_checked(penalty * drift) / 2)
    return {
        "energy": energy, "regularizer": regularizer,
        "objective": _checked(energy + regularizer),
        "private_gradient_squared": _square_sum(gx),
        "map_gradient_squared": _square_sum(
            g for pair in gm for matrix in pair for row in matrix for g in row),
        "map_drift_squared": drift, "map_norm_squared": _square_sum(all_coefficients),
        "gx": tuple(gx), "gm": tuple(gm), "xt": xt, "mt": mt,
        "expressions": expressions,
    }


def _step(requested, trace, gradient_squared):
    # A positive semidefinite block Hessian has spectral radius <= trace.
    if not gradient_squared:
        return ZERO
    if not trace:
        raise ArithmeticError("nonzero gradient with zero block trace")
    return min(requested, _checked(1 / trace))


def _snapshot(tick, x, maps, initial_x, offsets, edges, metrics, opinion_step, map_step):
    result = {key: _format(metrics[key]) for key in (
        "energy", "regularizer", "objective", "private_gradient_squared",
        "map_gradient_squared", "map_drift_squared", "map_norm_squared")}
    result.update(
        tick=tick, opinion_step=_format(opinion_step), map_step=_format(map_step),
        private_drift_squared=_format(_square_sum(
            _checked(a-b) for a, b in zip(x, initial_x))),
        global_section=metrics["energy"] == 0,
        stationary=not (metrics["private_gradient_squared"] or metrics["map_gradient_squared"]),
        opinions={v: [_format(p) for p in x[span]] for v, span in offsets.items()},
        maps={edge[0]: {
            "tail_map": [[_format(p) for p in row] for row in pair[0]],
            "head_map": [[_format(p) for p in row] for row in pair[1]],
        } for edge, pair in zip(edges, maps)},
        expressions={name: {key: [_format(p) for p in vector]
                            for key, vector in value.items()}
                     for name, value in metrics["expressions"].items()},
    )
    return result


def adapt(model):
    """Run atomic alternating ticks; retain only complete committed states."""
    (x, offsets, free, edges, maps, movable, opinion_step,
     map_step, penalty, steps) = _parse(model)
    initial_x, initial_maps = x, maps

    def measure(state, matrices):
        return _measure(state, matrices, initial_maps, offsets, free, edges, movable, penalty)

    try:
        metrics = measure(x, maps)
        history = [_snapshot(0, x, maps, initial_x, offsets, edges, metrics, ZERO, ZERO)]
    except _ArithmeticLimit as exc:
        raise ModelError("initial adaptive arithmetic limit exceeded") from exc
    failed_tick = None
    status = "stationary" if history[-1]["stationary"] else "step_limit"
    for tick in range(1, steps + 1):
        if status == "stationary":
            break
        try:
            ax = _step(opinion_step, metrics["xt"], metrics["private_gradient_squared"])
            next_x = tuple(_checked(v - _checked(ax*g))
                           for v, g in zip(x, metrics["gx"]))
            middle = measure(next_x, maps) if ax else metrics
            if ax and middle["objective"] >= metrics["objective"]:
                raise ArithmeticError("private block failed strict objective descent")
            ar = _step(map_step, middle["mt"], middle["map_gradient_squared"])
            next_maps = tuple(tuple(tuple(tuple(
                _checked(v - _checked(ar*g)) for v, g in zip(row, grow))
                for row, grow in zip(matrix, gmatrix))
                for matrix, gmatrix in zip(pair, gpair))
                for pair, gpair in zip(maps, middle["gm"]))
            next_metrics = measure(next_x, next_maps) if ar else middle
            if ar and next_metrics["objective"] >= middle["objective"]:
                raise ArithmeticError("map block failed strict objective descent")
            snap = _snapshot(tick, next_x, next_maps, initial_x, offsets, edges,
                             next_metrics, ax, ar)
        except _ArithmeticLimit:
            status = "arithmetic_limit"
            failed_tick = tick
            break
        x, maps, metrics = next_x, next_maps, next_metrics
        history.append(snap)
        if snap["stationary"]:
            status = "stationary"
    return {"status": status, "steps_completed": len(history)-1,
            "failed_tick": failed_tick, "history": history}
