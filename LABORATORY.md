# CULT-008 — THE LABORATORY

One authoritative Python research environment, two ways to interact with it.

## Python workspace

Python 3.11+, standard library only. From the repository root:

    uv run --no-project python workspace.py
    uv run --no-project python -m unittest discover -s tests -v

Edit the Python MODEL dictionary, choose COMMAND from run, propagate, discourse, audit, masks, echo, emerge, and call cultography.lab.execute(command, model, max_rounds=16). Results are the original exact engine receipts; save_receipt writes canonical JSON and verify recomputes it. All seven research engines remain independent and unchanged.

## Browser laboratory

    uv run --no-project python scripts/build_lab.py

Open site/index.html directly in a current desktop browser. The entire laboratory is one self-contained HTML file generated from plain HTML, CSS and JavaScript, with no CDN, build-time JS package manager, web API or remote computation. The build runs and verifies every reference fixture using Python and embeds the resulting catalog. Select an engine and reference experiment, edit the structured fields, inspect the graph, or edit exact JSON. Population agents can be linked/unlinked by selecting two nodes before a result exists. Use the trajectory slider and sweep selector to inspect committed states. Undefined metrics remain undefined, not zero.

The static browser has an independent BigInt rational implementation of CULT-007 population/sweep dynamics, with the same update schedule and state measurements. It produces a **preview**, not an authoritative SHA-256 receipt. Other engines display matching build-time Python receipts; arbitrary changed inputs for them require the Python executor. Static Pages is not a general Python execution service. This scope is intentional: no duplicate unverified ports of the other six engines.

## All engines in the same visual editor

    uv run --no-project python scripts/serve_lab.py

Open http://127.0.0.1:8765/ (or the printed port). The local server binds only to IPv4 loopback, requires the exact loopback Host and Origin for JSON POST requests, accepts only known engine commands, and does not execute uploaded Python/HTML or write user files. It uses the same generated interface. All seven engines can be executed and any receipt replay-verified locally. No CORS or external service. Do not expose or proxy this development server to other machines; it is single-user and not a hardened multiuser sandbox.

## Exports and trust

- Experiment JSON is portable input. BP rounds are a separate workspace control; Python and HTML exports preserve it. JSON-only exports use the ordinary engine model format; pass nondefault BP rounds separately when using the CLI.
- Standalone Python export contains readable editable JSON model lines and a base64 ZIP of the exact Python package and Apache-2.0 license from the build. Run with Python 3.11+; it extracts no files from the archive, uses a temporary ZIP import path, executes the selected engine, checks replay, and writes canonical receipt JSON to stdout. Treat generated scripts as code; inspect before running. No dependencies or repo checkout needed.
- Standalone HTML export embeds the current model, engine, rounds and available result plus the same local assets/catalog, and opens offline with editing and population preview intact. Saved/imported receipts are marked unverified until local Python replay. Static exports do not embed a running Python interpreter. User content is encoded as JSON and rendered with textContent; no user-provided HTML or scripts are executed.
- Receipt export is available for Python receipts, not browser previews. Downloads use compact canonical ASCII JSON with a trailing newline and enforce the same 16 MiB limit as receipt import/replay. The on-screen inspector remains pretty-printed. Imported receipts may be replayed using the local server or CLI; their checksum alone does not establish authenticity. Editing any input invalidates results. Pending raw JSON is applied before run/export.
- Browser JSON rejects duplicate keys, floating-point tokens and unsafe integer literals; use rational strings for large weights. Python accepts its existing full numeric input contract. The visual field editor is bounded; the JSON editor remains available for large inputs.

## Pages deployment

The workflow builds site/index.html on main and uploads a GitHub Pages artifact. Repository Settings > Pages > Build and deployment > Source must be GitHub Actions. If Pages is not enabled, the owner must configure this once and run the workflow. Intended URL: https://qsolkcb.github.io/CULTography/ . Local build and exports do not depend on Pages.

## Verification and limits

Python build checks each fixture's receipt, CI checks legacy engines and the generated catalog. Browser differential tests use Node only as a development/CI test harness (no npm packages or Node runtime for users); headless Chromium smoke tests exercise editor, exports and local mode as available. Browser arithmetic limits use BigInt; results from untested inputs should be independently reproduced using Python. The application is a synthetic research tool, not a real-world profiling or empirical social-science model.
