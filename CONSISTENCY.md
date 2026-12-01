# CULT-004 — Local-to-global consistency audit

Given normalized rational probability tables on a cover of a finite product state space, determine whether a joint probability distribution can reproduce them exactly. This differs from multiplying the tables as factor potentials: the tables here are prescribed marginals, not unnormalized factors.

## Algorithm and correctness

For every pair of contexts, marginalize both tables to the intersection in sorted variable order, respecting each table's declared scope order. Record every disagreement. Higher intersections agree when pairwise intersections agree because marginalization composes. Empty intersections have unit mass for normalized tables.

For compatible inputs, let p be the vector of nonnegative joint masses in lexicographically sorted variable order (domain order retained), and form the equations A p = b, including normalization and every prescribed marginal cell. A column projecting to any zero cell must have mass zero, so remove it. Empty support proves infeasibility. Exact rational row elimination detects inconsistent equalities, independently of nonnegativity.

For the remaining consistent equalities of rank r on n supported columns, enumerate r-column subsets in lexicographic order. Solve each square basis, discard singular bases and negative solutions, extend the result by zero on nonbasic columns, and verify each candidate against all original equations. Distinct feasible vectors are witnesses.

Proof of completeness: the feasible set is a bounded polytope (nonnegative masses summing to one). A nonempty bounded polytope has a vertex. At any vertex the columns supporting positive mass are independent: otherwise a nonzero kernel perturbation supported there could move in both directions while preserving feasibility, contradicting extremality. Extend those independent columns to a rank-r basis. Thus every vertex is enumerated, including degenerate ones. A bounded polytope with more than one point has at least two distinct vertices. Duplicate basis representations of one point are not counted twice.

## Status contract

| Status | Meaning |
| --- | --- |
| local_inconsistent | Explicit mismatched overlap; no extension |
| globally_infeasible | Empty support, inconsistent equalities, or complete basis search found no feasible point |
| unique | Complete basis search found exactly one distinct feasible vertex |
| nonunique | Two distinct exact feasible witnesses; enumeration may stop early |
| inconclusive | Budget exhausted before a decisive result; zero or one witness |

search_exhausted refers specifically to completed basis enumeration, not the earlier logical proofs. basis_count and rank are null when not computed. An inconclusive result with one witness establishes existence, not uniqueness; zero witnesses does not establish infeasibility. Witnesses include every joint assignment, including zero masses. A receipt is a replayable computational record, not an independent Farkas certificate or a digital signature.

## Input format

JSON object: variables (name -> ordered nonempty list of distinct state strings), contexts (list of id, scope and probabilities), optional max_bases (integer 0..4096, default 4096). Every variable must be covered. Scopes may be empty or reordered; context ids unique. Each flat table follows Cartesian product order, last scope coordinate fastest. All probabilities must be nonnegative exact rational strings or integer literals as in CULT-001 and sum exactly to one. No implicit normalization, floats or booleans. Up to 16 variables, 16 total joint assignments, 16 contexts and 128 equality rows including normalization. Names and states at most 128 characters; rational input components at most 128 digits. Limits are intentionally small for exact auditable reference experiments, not a claim of efficient general LP solving.

## Experimental controls

- frustrated-triangle: three binary pairwise anti-correlations with consistent singleton marginals, but empty common support.
- soft-triangle: all local cells strictly positive; each pair disagrees with probability 3/4, so expected disagreement count 9/4 exceeds the maximum 2 for any binary triple. Nonnegative global extension impossible even though the support is full.
- parity: uniform pair marginals with two different joint distributions (even and odd parity).
- unique-chain: exact equality on both pairs, uniform common bit; unique joint supported on 000 and 111.
- tree-nonunique: uniform adjacent pair marginals admit multiple joint distributions. Tree-factorized reconstruction adds a conditional-independence assumption; it is not uniqueness among arbitrary joints.
- overlap-mismatch: incompatible shared B marginal.
- budget-exhaustion: no search permitted, no feasibility conclusion.

See [THEOREM-5.15.md](THEOREM-5.15.md) for the revision-specific mathematical audit.

## Reproduction

    uv run --no-project python -m cultography audit experiments/consistency/soft-triangle.json > audit.json
    uv run --no-project python -m cultography verify audit.json

Schema cultography.consistency.v1, engine 0.4.0. Existing engine identifiers and receipt schemas remain unchanged. The CLI retains the existing 16 MiB receipt limit. General cohomology computation, holonomy and HATCC implementation are not part of this release.
