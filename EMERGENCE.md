# CULT-007 — Community formation and fragmentation

A bounded deterministic adaptive-network model for synthetic scalar private opinions and public expressions. This is a phenomenological extension of the private/expression distinction, not a direct integration of the CULT-005 gradient engine, probabilistic BP, holonomy or the CULT-006 evidence transport model. No inference about real people or groups.

## Model and schedule

An agent has private opinion x and public expression y in [-1,1]. The undirected graph has a fixed set of permitted edges, of which a subset is currently active. Let m_v be the mean of neighbors' old public expressions; if isolated, use y_v. Let a=private_rate, b=anchor_rate, c=social_rate, with a,b,c nonnegative, a<=1 and b+c<=1.

    x'_v = (1-a)*x_v + a*m_v     if unpinned and has neighbors
         = x_v                    otherwise
    y'_v = (1-b-c)*y_v + b*x'_v + c*m_v

All neighborhood means use the previous complete graph and expression state. All private coordinates are updated first, then all expressions with the new private state and old neighbor means. A pinned agent freezes only x. These convex combinations preserve [-1,1], without clipping. No averaging-induced conservation of the population mean is claimed.

After both updates, compute absolute distance on the selected private or public basis. For each permitted pair, retain an existing edge if distance <= leave; create an absent edge if distance <= join. Require 0 <= join <= leave <= 2. Equality is inclusive; the gap permits hysteresis. Rewiring disabled keeps the initial graph. The rule evaluates every permitted pair synchronously; a newly formed edge affects averaging only at the next tick. By default every unordered distinct pair is permitted. The graph is simple, undirected and unweighted.

## Measurements

Community means a connected component (including isolates). This is a precise operational definition, not a general community detection or clustering algorithm. A bridge can connect internally disparate subgroups. Splits and merges use intersection of previous and new component memberships: a previous component intersecting multiple next components splits; a new component intersecting multiple previous components merges. Both can occur within one tick. No persistent community ID is asserted.

Each snapshot records both state vectors, all active edges, added and removed edges, components, sizes, split/merge events, and exact metrics:

- Private/public population mean and variance. Variance is population variance (divide by N), decomposed into within-component and between-component terms weighted by component size. The engine checks total = within + between exactly.
- Mean squared difference over all unordered distinct pairs and separately over active edges, for each state vector. Null when there are no such pairs, not zero agreement.
- Mean squared expression gap (x-y)^2 across agents. No claim that this measures dishonesty.

No objective descent or universal convergence theorem is asserted for this model. Fixed point requires equality of the complete private/public/edge state on successive ticks. Periodic requires exact repeat of a previous nonconsecutive complete state. Step_limit means no such termination was detected within the horizon (including zero ticks). A repeated state is included in the trajectory. Arithmetic_limit preserves only the last complete committed tick and identifies the failed tick. Initial arithmetic failure rejects input.

## Input contract

kind population, agents (object mapping unique names to objects with private, public and optional boolean pinned default false), edges (list of unordered two-name arrays), steps (integer 0..24), private_rate, anchor_rate, social_rate, join, leave, basis (private or public), optional allowed_edges and boolean rewire (default true). Up to 16 agents. Duplicate edges including reversed duplicates, loops and unknown endpoints rejected. Initial edges must be permitted. Exact numeric syntax follows CULT-003: signed integer literals or rational strings, at most 16 digits per component. No float or boolean numeric values. Intermediate rational guard 16,384 bits, CLI input/receipt 16 MiB. No random scheduling.

kind sweep, base (valid population experiment), variants (1..8 objects with unique id and overrides). Overrides may change only private_rate, anchor_rate, social_rate, join, leave, basis and rewire. All runs start independently from the same base graph, opinions and horizon; validate all variants before execution. Each run emits its own complete result and termination status. No nested sweeps, arbitrary parameter injection or inferred population statistics. Sensitivity observations are conditional on this initial state and model.

## Analytical controls

| Fixture | Expected result |
| --- | --- |
| fragmentation | one connected path of four pinned-by-rate opinions splits into two homogeneous pairs; population variance stays 1 |
| formation | four isolates form two components without private movement |
| reconnection | two equal private opinions, opposed public expressions, anchor 1/4; split tick 1, reconnect tick 5 |
| masked-agreement | private -1,+1 and public 0,0; public-based connection despite private disagreement 4 |
| fixed-consensus | fixed link, private rate 1/2, anchor 1; both states reach zero in one update |
| oscillation | full private/public averaging swap with rate 1; exact period two |
| allowed-links | permitted topology excludes a compatible third agent |
| threshold-sweep | narrow/medium split, wide creates clique, fixed retains path |
| expression-sweep | same private population; private basis separates, public basis connects, private anchoring removes the mask |

The fragmentation control demonstrates that falling edge disagreement can reflect removal of disagreeing edges rather than any opinion change. The reconnection control illustrates a transient topology event, not permanent fragmentation. The public-based connection is not evidence of genuine private consensus. All fixtures are synthetic analytical expectations and regression controls; no empirical claims or new general social theory.

## Reproduction

    uv run --no-project python -m cultography emerge experiments/emergence/reconnection.json > emerge.json
    uv run --no-project python -m cultography emerge experiments/emergence/threshold-sweep.json > sweep.json
    uv run --no-project python -m cultography verify sweep.json

Receipt schema cultography.emergence.v1, engine 0.7.0; previous engine identifiers and algorithms unchanged. Deterministic SHA-256 receipt replay is not a digital signature. Interactive visualization remains CULT-008.
