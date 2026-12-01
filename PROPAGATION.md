# CULT-002 — Conventional sum-product

Given finite nonnegative rational factors, let h_v be the evidence indicator (all ones when unobserved). Start both directed messages on every variable–factor edge with the uniform distribution. Each synchronous round uses only the preceding complete message snapshot:

    m(v -> a)(x_v) proportional to h_v(x_v) product_{b != a} m(b -> v)(x_v)
    m(a -> v)(x_v) proportional to sum_{x_{S_a minus v}} f_a(x) product_{u != v} m(u -> a)(x_u)
    b_v(x_v) proportional to h_v(x_v) product_a m(a -> v)(x_v)

Normalize each vector by its exact sum. No damping, tolerance, randomness or floating point. Factor IDs are input list indices. Factor graph topology is determined on the bipartite incidence graph, including repeated scopes and disconnected components.

A fixed point is exact equality of complete directed normalized message states in consecutive rounds. A periodic state repeats an earlier nonconsecutive state; period is the round difference. Round limit is not convergence. Zero message stops without committing a partial round. A zero constant factor also produces zero_message before round one. If final belief normalization fails, beliefs are null even if the termination status is fixed_point or periodic. An arithmetic limit during message updates stops without publishing partial estimates. belief_status independently records available, unavailable (aborted updates), zero_belief, or arithmetic_limit (final normalization exceeded the bit bound). failed_round identifies an aborted message round, null for failures outside updates. A returned belief is a singleton estimate, not a joint distribution. The engine checks all variables for zero belief even if they are not requested. Isolated variables use their evidence indicator.

On a forest with valid evidence and positive partition, converged sum-product singleton beliefs are exact in ideal arithmetic. On cyclic graphs neither fixed points nor locally normalized beliefs certify correctness or global realisability.

## Comparison

The exhaustive oracle is unchanged and is called separately on the original joint query. Its exact joint is marginalized for each requested singleton. Report total variation TV = half the sum of absolute probability differences. agreement is match/mismatch for returned queried singleton estimates (even on round limit or periodic termination), undefined if no estimate, no_exact_distribution if the oracle cannot normalize, no_query for an empty valid query with available beliefs. Match is scoped to these singleton marginals, not a certificate about the joint, all evidence, or truth.

## Controls

- correlated-pair: forest, evidence A=1, exact B=(1/4,3/4).
- loopy-ternary: three identical factors with matrix [[2,1,0],[1,1,1],[0,1,2]]. All row and column sums are 3, hence uniform messages are a fixed point at round 1. Exact singleton weights are the diagonal of the cube of this matrix: (13,9,13); normalize by 35. BP=(1/3,1/3,1/3); TV=8/105 for every singleton.
- periodic-pair: two distinct diagonal factors diag(1,2) and diag(2,1) on the same two binary variables form an incidence cycle. Uniform initialization returns to its full directed state after four rounds, while exact queried singleton marginals are uniform. Periodic is not fixed-point convergence even when the sampled marginals match.
- frustrated-triangle: all three binary inequality factors give uniform messages at a fixed point, yet Z=0. No meaningful error metric against a nonexistent exact distribution.

These are synthetic analytical controls, not evidence about actual communities or a theorem-specific audit.

## Bounds and execution

Same finite model format and input bounds as CULT-001. Default 16 rounds, configurable 1..64; exact intermediate BP rational components limited to 8192 bits. Work estimate (factor table sizes times squared arity, plus domain sizes times squared degree-plus-one) times rounds-plus-one at most 2,000,000; directed history cells times rounds-plus-one at most 200,000. These are conservative resource limits, not runtime or memory guarantees. Large exact oracle calculations retain their existing limits. Cyclic rational arithmetic can grow quickly; arithmetic_limit is an experimental outcome, never an approximation.

    python -m cultography propagate experiments/loopy-ternary.json --max-rounds 16 > bp.json
    python -m cultography verify bp.json

Propagation receipts use cultography.propagation.v1 and engine 0.2.0, including max_rounds in the hashed payload. Existing exact inference receipts retain engine 0.1.0 because that algorithm and serialization are unchanged. Both schemas use full replay and the same canonical JSON and byte limit; neither is a signature.
