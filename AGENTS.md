# Agent and contributor contract

- Prefer Python standard library, uv, local execution, exact arithmetic and inspectable code.
- Keep the exhaustive oracle independent from future approximate inference engines.
- No mandatory network, cloud runtime, Node, Docker or external dependencies.
- Use synthetic inputs; no inference of real people's private beliefs.
- Document assumptions, exact equations, limits, and expected vs observed results.
- Reject invalid inputs explicitly; never silently normalise impossible distributions.
- Preserve canonical receipt semantics; version incompatible changes.
- Run unit tests and fixture replay; report executed vs inferred evidence and exact commit SHA.
- Do not weaken tests to pass CI. Report counterexamples and limitations.
- Preserve Apache-2.0 and attribution. No speculative coauthorship or endorsement.
- Separate analytical proofs, computational observations and interpretations.
- Work through PRs; do not merge, tag or publish research without owner approval.
