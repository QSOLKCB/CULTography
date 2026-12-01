# CULT-003 — Fixed-map discourse sheaf dynamics

Reference: Jakob Hansen and Robert Ghrist, Opinion Dynamics on Discourse Sheaves, arXiv:2005.12798v1 (26 May 2020), sections 2–5. https://arxiv.org/abs/2005.12798v1

This implements the fixed linear restriction-map, Euclidean-inner-product model and a discrete explicit Euler approximation of the diffusion equation, including pinned vertices as a harmonic-extension control. It is not a reproduction of every paper experiment, not a probability model and not the adaptive expression-map dynamics of sections 8–9.

## Mathematical contract

Each vertex v has a rational vector x_v in its opinion stalk. Each oriented edge e has its own discourse dimension and two rectangular restriction matrices R_tail and R_head. Orientation is an accounting convention, not a directed influence rule.

    D_e x = R_head x_head - R_tail x_tail
    L = D^T D
    E(x) = (1/2) ||D x||^2
    gradient E = L x
    x_free[t+1] = x_free[t] - step * (L x[t])_free

Pinned coordinates remain exactly fixed. The free gradient is computed using all incident edge residuals, including contributions from pinned vertices. No clipping, renormalisation or floating-point tolerance. States are coordinates in a rational subspace of the paper's real vector spaces; they need not stay within [-1,1].

The step is positive and must satisfy step * trace(L_free,free) <= 1. The trace bounds the largest eigenvalue of this positive semidefinite principal block, so a nonstationary update strictly decreases energy: E(x-step*g)-E(x) <= -step*||g||^2/2. Here g is the free gradient extended by zero on pinned coordinates. If the trace is zero, free gradients vanish. The bound is sufficient, not necessary, and deliberately conservative. Exact finite stationarity is not the same as asymptotic convergence.

A global section means D x=0 (zero energy). Stationarity means the free gradient vanishes. With pinned vertices it can occur with positive energy. Distinct private vectors may yield compatible expressions, including because a restriction map omits coordinates. Zero energy does not prove empirical correctness, and zero vectors are always a global section of an unconstrained linear sheaf.

## Input and output

JSON object: vertices (name -> nonempty ordered rational vector), edges (ordered list of id, tail, head, tail_map, head_map), step (positive rational), steps (integer 0..64), optional pinned (list of distinct vertex names). Matrices are nonempty row-major arrays; widths equal the endpoint vertex dimensions and row counts agree. Parallel edges supported; self loops excluded. Names are nonempty strings at most 128 characters. Coefficients are signed integer literals or strings matching optional minus followed by 1..16 digits, optionally slash and 1..16 denominator digits; denominator nonzero, no floats/booleans. Limits: 64 total vertex coordinates, 64 edges, 128 total edge coordinates, 64 steps, 16,384 bits per intermediate rational component. These limits are conservative, not runtime guarantees.

The result includes the initial and every committed step, exact opinions, disagreement energy, squared free-gradient norm, stationarity and global-section flags; final endpoint expressions and oriented residuals; trace bound and termination reason. Signed rational outputs are reduced decimal strings. Status stationary means exact free-gradient zero; step_limit means a nonstationary state at the configured horizon; arithmetic_limit preserves the last complete state and names the failed tick. Invalid input or arithmetic overflow during initial measurement is rejected. The CLI retains its 16 MiB input/receipt limit. No partially updated step is emitted.

## Analytical controls

| Fixture | Expected observation |
| --- | --- |
| consensus | (-1,+1) reaches (0,0) in one step, energy 2 -> 0 |
| selective-disclosure | (1,7) and (1,-3) agree on their disclosed first coordinate; zero energy |
| opposed-expression | private -1 and +1 agree in discourse under opposite scalar restriction maps |
| pinned-conflict | endpoints -1,+1 fixed; middle 2 -> 0; stationary energy 1, not a global section |
| signed-cycle | one sign-reversing edge creates disagreement; finite safe steps reduce energy |
| rectangular | 2D and 1D vertex stalks map into a 2D edge stalk; exact first-step control |

These are synthetic analytical examples, not observations of people. Fixed maps are configured by the experimenter; no agent learns to lie in this release. Adaptive expression maps, broader local-global obstructions and holonomy are future work.

## Reproduce

    python -m cultography discourse experiments/discourse/pinned-conflict.json > discourse.json
    python -m cultography verify discourse.json

Discourse receipts use cultography.discourse.v1, engine 0.3.0. The exact and propagation engines remain 0.1.0 and 0.2.0 respectively, with their existing schemas and replay behavior preserved.
