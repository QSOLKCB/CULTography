# CULT-009 — Adversarial verification

This milestone extends the instrument's regression coverage and records evidence; it does not certify the instrument or replace independent review. The authoritative baseline is merged CULT-008 commit 90597a9e57af66334a8db2216bed98ecb4e86065. All seven mathematical engine identifiers and receipt schemas remain unchanged.

## Acceptance matrix

- Exact inference: independent mixed-radix factor lookup, enumeration and conditional normalization on 64 seeded rational models; positive constant scaling invariance.
- BP: same generated trees checked against the independent marginal sums, not against BP's internal messages or the production oracle alone.
- Discourse and masks: recompute endpoint expressions and energy from explicit matrices and trajectory states; verify pinned states, frozen maps and regularization.
- Marginal extension: symmetric binary triangle family crossing the exact disagreement boundary 2/3; validate all returned witness marginals. This is an analytical family, not a general independent LP solver.
- Holonomy: direct scalar closed-walk multiplication and orientation checks.
- Evidence: enumerate individual walks independently of aggregate packet counters; deduplicated posterior recomputation.
- Emergence: independent reachability and pair-difference population variance identity.
- Receipts: pin one baseline SHA-256 payload digest for each engine, reject modified results, engine versions and schemas even when the attacker recomputes the digest.
- Laboratory: keep existing differential tests, large receipt round-trip and real Chromium smoke. A delayed file read must not replace a later model or reference selection.
- Reproducibility: compare complete generated HTML bytes under two Python hash seeds; capture exact git head/tree and subprocess evidence.

For symmetric binary triangles, each assignment has either zero or two disagreements, so three equal pair-disagreement probabilities d require 3d <= 2. For 0<d<2/3, a symmetric positive joint can be constructed as a mixture of uniform mass on the two constant assignments and uniform mass on the other six assignments; small positive/negative parity perturbations preserve all pair marginals. At d=0 the constant assignments have mass 1/2 each; at d=2/3 the constant assignments have zero mass and each remaining assignment has mass 1/6, determined by the pair constraints. The new tests exercise all of these regimes.

## Run and retain evidence

From a clean checkout, with Python 3.11+:

    uv run --no-project python scripts/audit_exact_head.py --expected-head "$(git rev-parse HEAD)" --browser

Node and Chromium are development-only requirements for --browser. Without it, only Python and reproducible HTML checks execute. The script refuses a wrong or dirty HEAD, retains subprocess logs with SHA-256 digests and writes audit-reports/report.json. Nonzero subprocess exits or different generated HTML bytes fail the report. The CI audit job checks out the exact PR head (not the synthetic merge commit), runs the browser-inclusive audit and uploads logs/report even on failure. A passing report covers only those checks and the stated environment.

## Owner export acceptance

Owner-supplied v0.8.0 example was the public correlated-pair fixture. Local inspection found equal JSON models in the standalone Python export and HTML session, identical embedded package archives, and the same receipt in HTML and receipt.json. Embedded Git blob hashes for all 12 Python files and LICENSE matched the baseline tree. Replay of the matched embedded package produced the original 528-byte canonical receipt, with digest 62246fb3c9f1b25aaabc346e778477e461e53a26f8c5346b42c1351df0e212b6. The attached files themselves are not added to the repository. This is a single observed acceptance case, not a general portability guarantee.

## Independent gates before v1.0.0

Independent reviewer must pin the final candidate SHA, inspect the implementation and assumptions, seek counterexamples, and report exact reproducible defects (expected/actual, executed/inferred, severity). Review the theorem-specific argument separately from code tests. Review the local HTTP boundary, receipt/resource bounds, browser import/export trust, and scientific claim scope. Retain negative findings and limitations. Do not infer mathematical correctness from test counts, receipt integrity, CI, or agreement between related implementations. No release or publication authorization is implied by this report.
