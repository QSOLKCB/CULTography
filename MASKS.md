# CULT-005 — Adaptive private and expressed opinion dynamics

A synthetic, exact-rational experiment inspired by Hansen and Ghrist's discourse sheaves and adaptive communication maps (arXiv:2005.12798). This is a specified alternating discrete model with an optional regularizer, not a claim to reproduce every adaptive model in the paper. It does not infer actual private opinions, deception, motives or truth.

## Model

Reuse the linear vertex and edge spaces of CULT-003. For oriented edge e, write r_e = R_head x_head - R_tail x_tail. Let R0 denote the initial maps. Define

    E(x,R) = (1/2) sum_e ||r_e||^2
    J(x,R) = E(x,R) + (lambda/2) sum_incidence ||R - R0||_F^2

lambda >= 0 is an optional cost of changing maps. It is an experimental modelling choice, not a psychological measure. The private gradient at an endpoint with incidence sign s (-1 tail, +1 head) is the sum of s R^T r across its incident edges. The map gradient is s r x^T + lambda (R-R0). Frozen coordinates or matrices have zero active gradient.

Each tick first updates all enabled private coordinates synchronously with maps fixed, then updates all enabled map coefficients synchronously using the new private state. No simultaneous stale-gradient coupling. Each block is a convex quadratic when the other block is fixed. For a nonzero active gradient g, take alpha = min(requested_step, 1/trace(H)), where H is the active block Hessian. A zero active gradient takes step zero. For the private block, trace(H) is the sum of squares of restriction coefficients in free coordinate columns. For the map block, trace(H) is the sum over movable coefficients of x_k^2 + lambda. The trace bounds the largest eigenvalue, so every nonzero update decreases J by at least alpha*||g||^2/2. Consequently the full committed tick strictly decreases J. E alone need not decrease when lambda > 0. No claim of global minimization for the coupled nonconvex objective.

## Input

JSON fields: vertices, edges, steps, opinion_step, map_step; optional pinned (default []), regularization (default 0). Vertex vectors and edge matrices match CULT-003. Optional boolean adapt_tail/adapt_head per edge (default true) permit independent map freezes. Pinned vertices freeze private coordinates only. Zero step disables its whole block; positive values are upper bounds on each actual step. Both zero are permitted as a static measurement. Rational inputs follow CULT-003 (signed integer or rational string with at most 16 digits per component; no floats/booleans except explicit adapt flags). Nonnegative steps and regularization, 0..32 ticks, 256 total map coefficients in addition to CULT-003 graph bounds, 16,384-bit intermediate rational component guard. No clipping, renormalization, randomness or mandatory dependencies.

## Results

Each committed snapshot includes all private opinions, all restriction maps, both endpoint expressions and residuals per edge, raw disagreement energy, regularizer and total objective, squared private and map drift from initial states, map squared norm, squared active gradients, actual block steps, stationarity and global-section flags. Tick zero records zero step sizes. Zero active gradients mean stationary in the enabled subspace, not necessarily global agreement. Zero energy means compatible expressions for the current maps, not truthful opinions. Zero maps can erase all observable disagreement; report map norm explicitly.

status stationary means exact active gradients vanish; step_limit means the tick budget ended at a nonstationary state; arithmetic_limit means an attempted tick exceeded the rational bound, preserving the last complete tick (including maps and opinions). Initial arithmetic failure is invalid input for this bounded engine. No partial private block is committed if the subsequent map block fails. No asymptotic convergence guarantee. The CLI retains the 16 MiB input/receipt bound.

## Analytical controls

| Fixture | Expected result |
| --- | --- |
| expression-reversal | pinned -1 and +1, one movable map flips +1 to -1, E=0, private drift=0 |
| zero-map-collapse | both movable maps shrink to zero in one tick, E=0 without private change |
| regularized-expression | lambda=1, one movable map reaches 0; E=1/2, J=1, stationary but not a global section |
| private-consensus | frozen maps reproduce fixed-map CULT-003 identity control, private drift=2 |
| coupled | first private step gives (-1/2,+1/2), then tail map becomes 1/2; E=9/32 |
| context-dependent | same pinned agent uses distinct maps in two relationships; after four ticks maps 1 and -7/8 |
| rectangular | heterogeneous stalk dimensions, exact first map step and orientation invariance |

The zero-map case is a degeneracy control: reducing disagreement is not equivalent to transmitting more information. The regularizer penalizes departure from initial maps, not dishonesty. These controls do not characterize actual communities.

## Reproduce

    uv run --no-project python -m cultography masks experiments/masks/expression-reversal.json > masks.json
    uv run --no-project python -m cultography verify masks.json

Schema cultography.masks.v1, engine 0.5.0; earlier engine identifiers and replay behavior unchanged. Receipt verification recomputes the entire experiment and is not a signature. Holonomy, repeated evidence, community emergence and visualisation remain future work.
