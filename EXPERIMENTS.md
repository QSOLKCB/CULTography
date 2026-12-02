# Experiment format v1

An experiment is a UTF-8 JSON object with variables, factors, query and optional evidence. Unknown fields and duplicate JSON keys are rejected by the CLI.

- variables: object mapping nonempty variable names to ordered arrays of distinct, nonempty state labels (strings, not numbers).
- factors: list of objects with scope (ordered distinct variable names) and weights (flat table in Cartesian-product order, last scope coordinate varying fastest). An empty scope is a constant factor. An empty factor list is the uniform unnormalised model.
- weights: nonnegative integer literals or strings matching digits or digits/digits; denominator nonzero. Floats, booleans, signed strings and nonfinite values are rejected. Weight components limited to 128 digits.
- query: ordered distinct variable names; an empty query represents the scalar marginal.
- evidence: optional object mapping variables to allowed state labels. Defaults to no evidence.

Limits: 64 variables, 128 factors, 100,000 joint assignments, 128 characters per name/state, 16 MiB CLI input/output receipt size. These bounds are conservative defaults, not a guarantee of runtime for adversarial inputs. Use small synthetic cases. All arithmetic uses Python fractions.Fraction; no rounding.

Output contains partition Z, unnormalised evidence weight, evidence probability (null if Z=0), assignment count, query, and normalised joint marginal (null if evidence weight=0). Rational numbers are reduced decimal strings (numerator alone for integers, otherwise numerator/denominator). Output components may exceed Python's default integer-to-decimal conversion limit; the oracle serializes them using bounded decimal chunks without changing the interpreter-wide limit. The existing CLI receipt byte limit still applies. A zero partition and impossible evidence are separate valid diagnostic results, not malformed input. All query assignments, including zero-probability ones, are emitted in declared query/domain order.

## Receipts

The run command emits an envelope containing payload (schema, engine version, complete input and result) and SHA-256 of the payload. Canonicalisation is project-specific Python JSON with sorted keys, ASCII escapes, no insignificant whitespace or nonfinite values, encoded as ASCII. It is NOT RFC 8785. The trailing newline is not hashed. Identical input objects produce identical bytes within the same engine version; semantically equivalent but differently represented weights need not hash identically.

Verify checks the hash and recomputes the full receipt. An attacker can create a different valid receipt by changing the input and recomputing; this is not a signature or proof of provenance. Preserve the Git commit, Python version and original fixture independently for published evidence. No timestamps or timings are included in deterministic receipts. Exit codes: 0 success (including diagnostic zero mass), 1 verification mismatch, 2 invalid input or CLI usage. CLI outputs too large to replay are rejected.

For cross-version replay retain the original engine; the verifier checks the engine version and schema. CULT-002 keeps the unchanged exact engine at 0.1.0 even when the package version is 0.2.0. The separate propagation receipt schema is described in [PROPAGATION.md](PROPAGATION.md).

CULT-003 adds a separate [discourse model and receipt schema](DISCOURSE.md), retaining the exact and propagation engine identifiers independently of package version.

CULT-004 adds the [marginal consistency experiment format](CONSISTENCY.md), with its own receipt schema and unchanged legacy engine identifiers.

CULT-005 adds the [adaptive expression model and receipt schema](MASKS.md), retaining all earlier engine identifiers.

CULT-006 adds [cycle transport and evidence propagation models](ECHO.md) under a distinct replay schema, with earlier engine identifiers unchanged.

CULT-007 adds [population and sensitivity sweep experiments](EMERGENCE.md) under a distinct deterministic replay schema, with earlier engine identifiers unchanged.

CULT-008 provides [Python and browser workspaces](LABORATORY.md), without changing any existing engine identifier or receipt schema.
