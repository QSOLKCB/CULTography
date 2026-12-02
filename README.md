# CULTography

**Computational Cultography — An Experimental Laboratory for Belief Dynamics**

Apache-2.0 licensed. A dependency-free Python reference implementation and a browser-native interactive laboratory.

> Consensus is not truth. Convergence is not correctness. Local consistency is not global consistency.

## v1.0.0 — COMPUTATIONAL CULTOGRAPHY (CULT-010)

Reproducible research archive with exact source identity, all experiment inputs and replayable receipts, an offline laboratory, file-level integrity inventory and software citation/deposit metadata.

```sh
uv run --no-project python scripts/research_archive.py build --expected-head "$(git rev-parse HEAD)" --archive dist/CULTography-v1.0.0.zip
uv run --no-project python scripts/research_archive.py verify --expected-head "$(git rev-parse HEAD)" --archive dist/CULTography-v1.0.0.zip
```

See [research archive and release gates](RESEARCH-ARCHIVE.md). Candidate artifacts are not a publication or independent approval.

## v0.9.0 — ADVERSARIAL VERIFICATION (CULT-009)

Independent analytical controls across all seven engines, pinned legacy receipt hashes, deliberate rehashed tampering, exact-head execution reports and browser import race regression. Run the complete audit from a clean checkout:

```sh
uv run --no-project python scripts/audit_exact_head.py --expected-head "$(git rev-parse HEAD)" --browser
```

The report separates executed checks from independent human/agent approval. See [ADVERSARIAL.md](ADVERSARIAL.md). No mathematical engine version or receipt schema is changed.

## v0.8.0 — THE LABORATORY (CULT-008)

Two interoperable workspaces: edit `workspace.py` and run it with Python, or build/open the visual laboratory. The offline browser build includes replay-verified reference receipts from all seven engines, browser-native population experiments and exports to JSON, standalone Python and self-contained HTML.

```sh
uv run --no-project python workspace.py
uv run --no-project python scripts/build_lab.py
uv run --no-project python scripts/serve_lab.py
```

Open `site/index.html` directly for offline browser mode, or the printed loopback URL for live Python execution of every engine. See [LABORATORY.md](LABORATORY.md) for the execution and export contract. GitHub Pages uses the generated artifact once Pages is configured for Actions.

## v0.7.0 — EMERGENCE (CULT-007)

Deterministic synthetic adaptive networks with separate private and public states, hysteretic link formation and removal, exact community transitions and within/between-component variance. Explicit sensitivity sweeps compare identical starting populations.

```sh
uv run --no-project python -m cultography emerge experiments/emergence/reconnection.json > emerge.json
uv run --no-project python -m cultography emerge experiments/emergence/threshold-sweep.json > sweep.json
uv run --no-project python -m cultography verify sweep.json
```

Nine controls distinguish fragmentation, formation, reconnection, masked agreement, consensus, oscillation, permitted topology and sensitivity to thresholds and expression rules. See [EMERGENCE.md](EMERGENCE.md).

## v0.6.0 — ECHO CHAMBERS (CULT-006)

Exact fundamental-cycle holonomy for invertible discourse maps and independent repeated-evidence/provenance experiments. Compare common fixed-space dimension against coboundary nullity; compare naive packet counting against immutable-ID deduplication.

```sh
uv run --no-project python -m cultography echo experiments/echo/signed-cycle.json > holonomy.json
uv run --no-project python -m cultography echo experiments/echo/single-source-ring.json > echo.json
uv run --no-project python -m cultography verify echo.json
```

Ten synthetic controls distinguish nontrivial transport from repeated evidence, including an acyclic diamond and independent-source comparison. See [ECHO.md](ECHO.md).

## v0.5.0 — MASKS (CULT-005)

Adaptive opinion and expression maps with independently frozen blocks, exact alternating gradient steps, a map-drift regularizer and separately recorded private drift, map drift and public disagreement.

```sh
uv run --no-project python -m cultography masks experiments/masks/expression-reversal.json > masks.json
uv run --no-project python -m cultography verify masks.json
```

Seven controls distinguish private consensus, expression reversal, zero-map collapse, regularized stationarity, coupled updates, context-dependent expression and rectangular maps. See [adaptive model contract](MASKS.md).

## v0.4.0 — CONTRADICTION (CULT-004)

Exact local-to-global marginal extension audit with explicit overlap conflicts, nonnegative feasibility, unique/nonunique extension witnesses and honest search-budget diagnostics.

```sh
uv run --no-project python -m cultography audit experiments/consistency/soft-triangle.json > audit.json
uv run --no-project python -m cultography verify audit.json
```

Seven synthetic controls include a strictly positive globally infeasible triangle and parity-based nonuniqueness. See [consistency contract](CONSISTENCY.md) and the [revision-specific theorem audit](THEOREM-5.15.md).

## v0.3.0 — DISCOURSE (CULT-003)

Exact-rational fixed-map cellular sheaf diffusion with heterogeneous opinion/discourse dimensions, pinned vertices, energy descent and separate stationarity/global-section diagnostics.

```sh
uv run --no-project python -m cultography discourse experiments/discourse/pinned-conflict.json > discourse.json
uv run --no-project python -m cultography verify discourse.json
```

Six synthetic controls explore ordinary consensus, selective disclosure, opposed expression, pinned conflict, a signed cycle and rectangular restriction maps. See [discourse contract](DISCOURSE.md).

## v0.2.0 — PROPAGATION (CULT-002)

Conventional exact-rational sum-product on finite factor graphs, with deterministic synchronous rounds, exact fixed-point/repeat detection and singleton comparison against the independent exhaustive oracle.

```sh
uv run --no-project python -m cultography propagate experiments/loopy-ternary.json --max-rounds 16 > bp.json
uv run --no-project python -m cultography verify bp.json
```

The loopy ternary control has a uniform BP fixed point but exact marginals (13/35, 9/35, 13/35), with total variation 8/105. The frustrated triangle can also converge despite having no global distribution. These are analytical expectations checked by CI. See [propagation contract](PROPAGATION.md) for diagnostics and bounds.

## v0.1.0 — FOUNDATIONS (CULT-001)

Exact inference on small finite factor models using exhaustive enumeration and rational arithmetic. This is an independent reference oracle for belief propagation algorithms, not itself belief propagation or a model of real people.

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
