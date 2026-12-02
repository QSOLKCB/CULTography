# Research scope

## Question

How do local beliefs, expressed beliefs, local compatibility, global realisability and empirical correctness differ? The initial laboratory addresses only exact finite probabilistic inference; it does not equate probability weights with psychological belief, consensus with truth, or graphical-model message passing with sheaf Laplacian diffusion.

## Reference contract

For a finite product state space X and nonnegative rational factor tables f_a with scopes S_a:

    w(x) = product_a f_a(x restricted to S_a)
    Z = sum_x w(x)
    Z_e = sum_{x matching evidence e} w(x)
    P(q | e) = sum_{x matching e and q} w(x) / Z_e

If Z=0 no normalised model exists. If Z>0 but Z_e=0 the requested conditional is undefined. Otherwise exact enumeration is the reference result. Complexity is exponential in variable count; this is intentionally a small-case oracle and not a performance claim.

## Early analytical controls

The binary frustrated triangle has three pairwise inequality constraints. Each is satisfiable in isolation; all are jointly impossible because A != B and B != C imply A = C. Uniform distributions over the two unequal pair assignments agree on singleton overlaps but cannot be marginals of a joint probability distribution.

Even and odd parity on three binary variables give distinct joint distributions with identical pair marginals. These controls distinguish existence and uniqueness. They illustrate general marginal extension obstructions, not an automatic refutation of any categorical theorem under different assumptions.

Theorem 5.15 in the categorical belief propagation preprint is audited against the pinned v1 definitions in [THEOREM-5.15.md](THEOREM-5.15.md). The existence and uniqueness counterexamples apply to the stated marginalization setting; independent review remains required. They do not establish that HATCC fails.

## Reading

- Jakob Hansen and Robert Ghrist, Opinion Dynamics on Discourse Sheaves (2020), arXiv:2005.12798 — https://arxiv.org/abs/2005.12798
- Categorical Belief Propagation (2026), arXiv:2601.04456 — https://arxiv.org/abs/2601.04456

Future work must explicitly distinguish numerical convergence, mathematical consistency, correctness against the oracle, and empirical validation. Synthetic agents are not classifications of people or communities. No claim about real groups follows from the present experiments.

## CULT-002 conventional propagation

The conventional factor-graph sum-product experiment is specified in [PROPAGATION.md](PROPAGATION.md). The loopy ternary control separates exact message convergence from exact singleton correctness; the frustrated triangle separates convergence from global normalisability. Neither experiment models discourse-sheaf diffusion or proves a theorem-specific claim.

## CULT-003 discourse sheaves

The [fixed-map discourse experiment](DISCOURSE.md) implements the Euclidean cellular sheaf Laplacian and explicit Euler steps, with pinned vertices. It distinguishes zero disagreement from constrained stationarity and private opinions from edge-specific expressions. Adaptive maps and theorem-specific audits were deferred at that milestone.

## CULT-004 marginal extension

The [consistency audit](CONSISTENCY.md) treats prescribed marginals as equality constraints, not potentials. Exact bounded basis enumeration distinguishes feasibility and uniqueness from overlap agreement and returns explicit witnesses. The revision-specific audit identifies the precise hypotheses of Theorem 5.15. General cohomological diagnostics and holonomy remain future work.

## CULT-005 adaptive expression

The [adaptive expression experiment](MASKS.md) extends fixed discourse maps using exact alternating block descent with optional map-drift regularization. Private movement and public agreement are measured separately; zero-map collapse is a degeneracy control. The model does not infer deception or motive in real people.

## CULT-006 cycle transport and provenance

The [echo experiments](ECHO.md) separate invertible linear holonomy from repeated likelihood contributions. Fundamental rooted cycle constraints agree with exact coboundary nullity; the separate evidence control assumes immutable observation IDs and conditional independence between distinct IDs. No claim about HATCC or arbitrary correlated evidence follows.

## CULT-007 synthetic population dynamics

The [emergence experiment](EMERGENCE.md) uses a separate scalar adaptive graph model to study connectivity, fragmentation and reconnection with exact private/public disagreement metrics. Component membership is an operational definition; parameter sweeps are conditional on a fixed initial population. No direct coupling to holonomy or evidence likelihoods is claimed.
