# CULT-006 — Holonomy and circular belief reinforcement

Two independent synthetic models. Nontrivial holonomy is a change of coordinates/transport around a closed walk; repeated-evidence reinforcement is double counting of likelihood contributions. Neither implies the other. This is not a HATCC implementation or a general inference method for correlated observations.

## Holonomy (kind: holonomy)

Input fields: kind, vertices, edges. Vertex vectors and incidence matrices use the CULT-003 schema; no time steps or pins. Vertices supply dimensions and a probe vector at each component root (other initial vectors do not constrain sections). Require square, invertible endpoint maps and equal dimensions within each connected component. Singular or rectangular restrictions do not define reversible transport and are rejected, not pseudoinverted. Parallel edges allowed; no self loops. Maximum 16 vertices, 32 edges, 8 coordinates per vertex, plus the existing CULT-003 total-coordinate and edge-coordinate bounds.

For e:u->v, T_e=R_{v,e}^{-1} R_{u,e}; reversed traversal uses T_e^{-1}. The engine computes a deterministic breadth-first spanning forest (lexicographic roots and edge IDs). Let P_v transport root coordinates to v along the tree. For each non-tree edge e:u->v, the rooted closed walk goes root->u along the tree, traverses e, then v->root along reversed tree edges.

    H_e = P_v^{-1} T_e P_u

The product is ordered; factors need not commute. The receipt records the actual directed walk, H_e, whether it is identity, its fixed-space dimension, returned root probe and squared Euclidean probe displacement. A fixed probe is not proof that H_e is identity. Flat means every fundamental rooted cycle transport is identity (vacuously true on trees). Roots and tree choice determine the reported matrices; flatness and common fixed-space dimension do not depend on this choice. Under a root coordinate change G the rooted matrices conjugate by G. Euclidean displacement is basis-dependent and not a gauge invariant.

A compatible global section is determined by root values fixed by all fundamental cycle transports, propagated along the tree. The dimension of this common fixed space is d-rank(stacked H_e-I). The engine independently computes the nullity of the original discourse coboundary and requires the dimensions to agree. Zero dimension means only the zero section, not that no section exists. This is the invertible linear case, not general cellular sheaf cohomology. The arithmetic guard bounds intermediate rational components to 16,384 bits; exhaustion returns no partial holonomy conclusions.

## Evidence propagation (kind: evidence)

Input: kind, nodes (name -> strictly positive rational prior odds for a binary hypothesis H), links (ordered pairs [source,target] directed, no duplicates or self loops), events (distinct id, strictly positive likelihood_ratio, nonempty distinct seeds), steps (integer 0..12). Up to 16 nodes, 32 links, 16 immutable evidence IDs. Numeric syntax as in CULT-003 (16 digits per component, exact integer or rational string). Distinct IDs are assumed conditionally independent given H and given not-H, with the same likelihood ratio at every recipient. A shared ID denotes the same observation, including when seeded at several nodes. IDs are supplied provenance, not authenticated or discovered by the engine.

Tick zero seeds one copy per declared origin. At each subsequent tick, every copy in the previous frontier is forwarded along each outgoing link. All arrivals are counted, including returns to the origin. Counts aggregate identical packets rather than storing paths individually. No memory of beliefs is transmitted; the payload is the immutable evidence ID. A node compares two estimators using the SAME delivery trace:

    O_naive(v,t) = O_prior(v) * product_i LR_i ^ count(v,i,t)
    O_dedup(v,t) = O_prior(v) * product_{i: count(v,i,t)>0} LR_i
    P(H) = O / (1+O)

The second is the independent-observation control under the stated conditional-independence and immutable-ID assumptions. It is not a general correction for unknown correlations or semantic transformations. No new evidence is manufactured by traversal. Counts, arrivals, unique IDs, duplicate count, both odds/posteriors and absolute posterior difference are recorded for each node and committed tick. Tests cross-check deduplication against CULT-001's independent exhaustive oracle.

No-arrival tick ends quiescent without appending an empty tick; step_limit means the horizon ended (does not establish ongoing traffic beyond it). A cumulative count exceeding 256 for any node/ID yields copy_limit; intermediate rational overflow yields arithmetic_limit. Failed ticks are atomic, retaining prior complete history. Initial arithmetic failure is invalid input. No floating point, no stochastic scheduling or network access.

## Controls

| Fixture | Analytical observation |
| --- | --- |
| flat-cycle | scalar transports 2,3,1/6 compose to identity |
| signed-cycle | holonomy -1; common fixed dimension 0 |
| fixed-axis | reflection is nonidentity but fixes the supplied root probe |
| noncommuting | two shear transports each fix a line, common fixed space zero |
| forest | no cycles; section dimension is sum of root dimensions |
| single-source-ring | at tick 12 origin counts same LR=2 five times: naive 32/33 vs dedup 2/3 |
| diamond | acyclic repeated delivery produces naive 4/5 vs dedup 2/3 |
| independent-sources | two independent LR=2 IDs give 4/5 in both estimators |
| counterevidence | opposing ratios cancel once each; unequal repeat counts bias naive odds |
| shared-id | identical negative evidence at two seeds is one observation, not two |

The ring and diamond demonstrate why repeated evidence is not synonymous with geometric holonomy or even a directed cycle. These are analytical expectations checked by tests, not observations of real communities. The models intentionally do not couple transport to likelihood ratios.

## Reproduce

    uv run --no-project python -m cultography echo experiments/echo/signed-cycle.json > holonomy.json
    uv run --no-project python -m cultography echo experiments/echo/single-source-ring.json > echo.json
    uv run --no-project python -m cultography verify echo.json

Receipt schema cultography.echo.v1, engine 0.6.0, same deterministic canonical JSON and SHA-256 replay contract as previous engines. All earlier engine identifiers unchanged. Existing 16 MiB CLI limit applies.
