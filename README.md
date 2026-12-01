# CULTography

**Computational Cultography — An Experimental Laboratory for Belief Dynamics**

Apache-2.0 licensed. A dependency-free Python reference implementation and a planned VANILLAJS interactive laboratory.

> Consensus is not truth. Convergence is not correctness. Local consistency is not global consistency.

## v0.1.0 — FOUNDATIONS (CULT-001)

Exact inference on small finite factor models using exhaustive enumeration and rational arithmetic. This is an independent reference oracle for subsequent belief propagation algorithms, not itself belief propagation or a model of real people.

### Run locally

Python 3.11+; no runtime or test dependencies.

```sh
uv run --no-project python -m unittest discover -s tests -v
uv run --no-project python -m cultography run experiments/correlated-pair.json > receipt.json
uv run --no-project python -m cultography verify receipt.json
```

Alternatively use the same commands starting with `python3` instead of `uv run --no-project python`. Run from the repository root. No network required with a compatible interpreter already installed (use uv --offline if desired).

### Expected baseline results

| Fixture | Expected observation |
| --- | --- |
| correlated-pair | Z=16, evidence probability=3/4, conditional B=(1/4,3/4) |
| ternary-prior | Z=1, probabilities=(1/4,1/2,1/4) |
| frustrated-triangle | Z=0, no normalised global distribution for these hard factors |

These are analytical expectations, not empirical observations of communities. The tests also distinguish impossible evidence from zero partition and demonstrate nonunique reconstruction from pair marginals using even/odd parity.

## Documentation

- [Research scope and mathematical contract](RESEARCH.md)
- [Experiment format and receipt verification](EXPERIMENTS.md)
- [Roadmap](ROADMAP.md)
- [Contributor and agent rules](AGENTS.md)

The research is inspired by Jakob Hansen and Robert Ghrist's discourse sheaves, categorical belief propagation, and discussions of Cultography and belief propagation with Kirby Urner and Ryan Buchanan. This acknowledgement does not imply their endorsement or authorship of this software.

License: [Apache-2.0](LICENSE).
