<div align="center">

<img src="assets/cultography-banner.svg" alt="CULTography v1.0.0 — Computational Cultography" width="100%">

**An Experimental Laboratory for Belief Dynamics**

[**Launch the laboratory**](https://qsolkcb.github.io/CULTography/) · [**v1.0.0 release**](https://github.com/QSOLKCB/CULTography/releases/tag/v1.0.0) · [**Research archive**](RESEARCH-ARCHIVE.md) · [**Apache-2.0**](LICENSE)

[![CI](https://github.com/QSOLKCB/CULTography/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/QSOLKCB/CULTography/actions/workflows/ci.yml)

**7 mathematical engines · 44 experimental inputs · 49 replayable receipts · 10 implemented milestones**

</div>

> Consensus is not truth. Convergence is not correctness. Local consistency is not global consistency.
>
> Repetition is not corroboration. Silence is not agreement. Verification is not validation.

## What is CULTography?

CULTography is an open-source computational research instrument for examining the distinction between private opinions, public expressions, probabilistic inference, global compatibility, evidence provenance and emergent network structure. It combines a dependency-free exact-rational Python reference implementation with a browser-native visual workbench.

The [v1.0.0 release](https://github.com/QSOLKCB/CULTography/releases/tag/v1.0.0) completes the original CULT-001–010 implementation roadmap. Experiments use synthetic mathematical inputs, not profiles of real people. The seven engines have distinct assumptions; they are not a unified empirical theory of social behaviour.

## Start experimenting

### Visual laboratory — no installation

Open the [GitHub Pages laboratory](https://qsolkcb.github.io/CULTography/). Select an engine and reference experiment, change parameters, edit population connections, inspect trajectories and export your work.

| Capability | Static browser / offline HTML | Local Python laboratory |
| --- | --- | --- |
| Edit structured inputs and JSON | Yes | Yes |
| Inspect reference receipts for all seven engines | Yes | Yes |
| Run custom population models and sweeps | BigInt rational preview | Exact Python receipt |
| Run arbitrary custom inputs for all seven engines | Export to Python | Yes |
| Export HTML, Python and JSON | Yes | Yes |
| Replay-verify receipts | Use Python | Yes |

The static browser does not execute Python. Its independent population preview is not an authoritative receipt. [Laboratory documentation](LABORATORY.md) explains the trust labels and formats.

### Python workspace — all seven engines

Python 3.11+ and Git; no third-party runtime or test dependencies. Clone and select the immutable release:

```sh
git clone https://github.com/QSOLKCB/CULTography.git
cd CULTography
git checkout v1.0.0
uv run --no-project python workspace.py
```

Edit `workspace.py` or call the engines through the shared Python API:

```python
from cultography.lab import execute, read_experiment, save_receipt, verify

model = read_experiment("experiments/correlated-pair.json")
receipt = execute("run", model)
assert verify(receipt)
save_receipt("receipt.json", receipt)
```

Launch the complete local visual laboratory (IPv4 loopback only):

```sh
uv run --no-project python scripts/serve_lab.py
```

Open http://127.0.0.1:8765/. For a fully offline static build instead:

```sh
uv run --no-project python scripts/build_lab.py
```

Open `site/index.html`. All commands can also be run with `python3` instead of `uv run --no-project python`. With an existing compatible interpreter, no network is required.

### Exchange executable experiments

| Export | Purpose |
| --- | --- |
| `.json` | Portable experiment input; BP rounds are separate for raw JSON |
| `.py` | Standalone Python program with editable model and embedded reference package |
| `.html` | Self-contained editable offline laboratory with saved session |
| Receipt `.json` | Canonical result, input, engine identifier and SHA-256 digest |

Run an exported Python experiment and replay its receipt:

```sh
uv run --no-project python experiment.py > receipt.json
uv run --no-project python -m cultography verify receipt.json
```

Inspect generated scripts before execution. Imported receipts remain unverified until Python replay. No cloud computation or account is required for local experiments.

## Seven mathematical engines

| Milestone / command | Experimental capability | Contract |
| --- | --- | --- |
| CULT-001 / `run` | Exhaustive finite inference, exact partition and conditional marginals | [EXPERIMENTS](EXPERIMENTS.md) |
| CULT-002 / `propagate` | Sum-product, convergence and periodicity, oracle comparison | [PROPAGATION](PROPAGATION.md) |
| CULT-003 / `discourse` | Linear cellular sheaf diffusion, pinned states, energy descent | [DISCOURSE](DISCOURSE.md) |
| CULT-004 / `audit` | Overlap agreement, marginal-extension feasibility and uniqueness | [CONSISTENCY](CONSISTENCY.md) |
| CULT-005 / `masks` | Adaptive expression maps, private drift and map collapse | [MASKS](MASKS.md) |
| CULT-006 / `echo` | Invertible cycle transport and independent evidence-copy model | [ECHO](ECHO.md) |
| CULT-007 / `emerge` | Adaptive populations, fragmentation, reconnection and sweeps | [EMERGENCE](EMERGENCE.md) |

The release version is 1.0.0; mathematical engine identifiers remain 0.1.0–0.7.0 for receipt compatibility.

## Selected experimental controls

| Experiment | Analytical result reproduced by regression controls |
| --- | --- |
| [Correlated pair](experiments/correlated-pair.json) | Partition 16; conditional B = (1/4, 3/4) |
| [Loopy ternary](experiments/loopy-ternary.json) | BP fixed point differs from the exact marginal by TV = 8/105 |
| [Pinned conflict](experiments/discourse/pinned-conflict.json) | Stationary state with nonzero disagreement energy 1 |
| [Positive contradiction](experiments/consistency/soft-triangle.json) | Locally compatible strictly positive marginals, no global extension |
| [Parity](experiments/consistency/parity.json) | Distinct joint distributions with identical pairwise marginals |
| [Zero-map collapse](experiments/masks/zero-map-collapse.json) | Zero expressed disagreement without any private movement |
| [Single-source ring](experiments/echo/single-source-ring.json) | Five copies of one observation: naive 32/33 vs deduplicated 2/3 |
| [Fragmentation](experiments/emergence/fragmentation.json) | Edge disagreement vanishes while population variance remains 1 |

Example commands from the repository root:

```sh
uv run --no-project python -m cultography propagate experiments/loopy-ternary.json
uv run --no-project python -m cultography audit experiments/consistency/soft-triangle.json
uv run --no-project python -m cultography emerge experiments/emergence/threshold-sweep.json
```

These are synthetic controls, not empirical findings about communities. In particular, the [Theorem 5.15 audit](THEOREM-5.15.md) is revision-specific and requires independent mathematical review; it does not establish that HATCC fails.

## Verification and reproducibility

CULT-009 adds independent analytical controls, pinned legacy receipt hashes, rehashed-tampering tests, browser/Python differential checks and exact-head execution reports.

```sh
uv run --no-project python -m unittest discover -s tests -v
uv run --no-project python scripts/audit_exact_head.py --expected-head "$(git rev-parse HEAD)" --browser
```

The browser verification harness uses Node and Chromium only for development testing. The release candidate passed [all seven CI jobs](https://github.com/QSOLKCB/CULTography/actions/runs/46821704579), including byte-identical archive builds and replay of all 49 receipts. CI and replay are evidence of scoped executed tests, not independent approval or empirical validation. See [ADVERSARIAL.md](ADVERSARIAL.md).

### Reproduce the v1.0.0 research archive

Build from a clean checkout of **the release tag**, not an evolving main branch. The tag points to commit `a089581197eeb7c7177e78f46b78d764b8a8abee`.

```sh
git checkout v1.0.0
uv run --no-project python scripts/research_archive.py build --expected-head "$(git rev-parse HEAD)" --archive dist/CULTography-v1.0.0.zip
uv run --no-project python scripts/research_archive.py verify --expected-head "$(git rev-parse HEAD)" --archive dist/CULTography-v1.0.0.zip
(cd dist && sha256sum -c CULTography-v1.0.0.zip.sha256)
```

The ZIP contains tracked source, all experimental inputs, canonical receipts, an indexed catalogue, a standalone laboratory and a SHA-256 manifest. Verification reconstructs expected contents from trusted source rather than executing code from an untrusted archive. Byte-identical reproduction is scoped to the same toolchain. See [RESEARCH-ARCHIVE.md](RESEARCH-ARCHIVE.md).

## Roadmap and documentation

All ten milestones are implemented and included in v1.0.0. This status describes implementation and release, not independent certification.

| Version | Milestone |
| --- | --- |
| 0.1.0 | CULT-001 — Foundations |
| 0.2.0 | CULT-002 — Propagation |
| 0.3.0 | CULT-003 — Discourse |
| 0.4.0 | CULT-004 — Contradiction |
| 0.5.0 | CULT-005 — Masks |
| 0.6.0 | CULT-006 — Echo Chambers |
| 0.7.0 | CULT-007 — Emergence |
| 0.8.0 | CULT-008 — The Laboratory |
| 0.9.0 | CULT-009 — Adversarial Verification |
| 1.0.0 | CULT-010 — Computational Cultography |

- [Research scope](RESEARCH.md) and [experiment format](EXPERIMENTS.md)
- [Laboratory manual](LABORATORY.md) and [verification contract](ADVERSARIAL.md)
- [Research archive and limitations](RESEARCH-ARCHIVE.md)
- [Original roadmap](ROADMAP.md) and [contributor rules](AGENTS.md)

## Citation and acknowledgements

**Trent Slade — QSOL-IMC.** Cite the specific release and preserve the experiment receipts. See [CITATION.cff](CITATION.cff) and the [v1.0.0 release](https://github.com/QSOLKCB/CULTography/releases/tag/v1.0.0).

The research is inspired by Jakob Hansen and Robert Ghrist's discourse sheaves, categorical belief propagation, and discussions of Cultography and belief propagation with Kirby Urner and Ryan Buchanan. This acknowledgement does not imply their endorsement or authorship of the software.

Licensed under [Apache-2.0](LICENSE).

<div align="center">

**Construct. Observe. Challenge. Reproduce.**

</div>
