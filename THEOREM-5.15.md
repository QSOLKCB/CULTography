# Revision-specific audit: categorical belief propagation

Source: Enrique ter Horst, Sridhar Mahadevan and Juan Diego Zambrano, Categorical Belief Propagation: Sheaf-Theoretic Inference via Descent and Holonomy, arXiv:2601.04456v1, submission recorded 8 January 2026. Reviewed revision-specific HTML: https://arxiv.org/html/2601.04456v1 (section 5). This is an internal mathematical audit pending independent review, not a claim about all versions or the entire algorithm.

## Hypothesis mapping

- Definition 5.2: use a factor graph on binary A,B,C with pair factors AB, BC, CA. The three pair scopes form a cover of all variables and each factor is contained in a cover member. Allocate each factor to its own pair if allocation is required.
- Definitions 5.5–5.7: finite Cartesian product state spaces, with function values in the nonnegative real semiring and restrictions given by summation over eliminated coordinates.
- Definition 5.12: DD1 requires agreement of marginal restrictions on nonempty pair intersections. DD2 extends compatibility to higher intersections; Remark 5.13 explains why this follows by composition. Each pair intersection here is one binary variable; the triple intersection is empty. All local tables below have total mass one, so even restriction to the empty intersection agrees.
- Definition 5.14: a global function must marginalize to each local function.
- Theorem 5.15 asserts existence and uniqueness of such global gluing for all finite-state descent data. The examples are normalized nonnegative functions, a subclass of those allowed; any gluing has mass one by summing a local marginal.

## Existence counterexample

For each of AB, BC, CA, assign local masses (00,01,10,11) = (0,1/2,1/2,0). All shared singleton marginals are (1/2,1/2). A nonnegative global function reproducing the local tables must put all mass on A != B, B != C and C != A simultaneously. No binary triple satisfies them. Every global mass must therefore be zero, contradicting normalization. The fixture frustrated-triangle implements this construction.

A strictly positive version assigns (1/8,3/8,3/8,1/8) to each pair. The expected number of unequal pairs would be 9/4; every binary triple has at most two unequal pairs. This proves infeasibility without any zero local probability. The fixture soft-triangle independently audits the resulting nonnegative linear system.

## Uniqueness counterexample

Give each pair uniform mass 1/4 per assignment. Let p_even be 1/4 on 000, 011, 101, 110 and zero elsewhere; let p_odd be 1/4 on 001, 010, 100, 111 and zero elsewhere. Every pair assignment has exactly one completion of each parity, hence both distinct global functions have the prescribed marginals. Every convex mixture is also a gluing. The fixture parity enumerates two distinct exact witnesses.

## Proof issue and scope

The proof of Theorem 5.15 chooses a cover member containing the support of an entire global configuration. With full Cartesian assignments, a configuration is defined on all variables, and such a member need not exist. Also, summation over eliminated coordinates does not generally recover a function value at one assignment. The argument uses a pointwise function-gluing intuition that does not apply to the stated marginalization maps.

These are mathematical counterexamples to existence and uniqueness as stated in the reviewed revision. They do not establish that every downstream exactness result is false, that a particular HATCC run fails, or that the theorem cannot be repaired with additional hypotheses. Theorem 5.16 relies on 5.15 in its proof; its independent hypotheses and the HATCC model class require a separate audit.

No new general theorem of marginal extension is claimed. The bounded solver complements, rather than replaces, the analytical arguments.
