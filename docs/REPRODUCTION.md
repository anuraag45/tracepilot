# TracePilot reproduction

Use GNU Make or run the equivalent commands printed by `make -n`. On Windows set the paths to the interpreter executables explicitly.

- Runtime for the paper and application tests: Python 3.14.11. Use `make PYTHON=.venv/Scripts/python.exe setup-test`.
- Extended dev inventory runtime: Python 3.12.16. Use `make PYTHON=.venv-dev/Scripts/python.exe setup-extended-windows`.
- Legacy RCD runtime: Python 3.8.20. Use `make RCD_PYTHON=.venv-rcd/Scripts/python.exe setup-rcd`. The Make target installs the pinned upstream causal-learn overrides.
- Re-run the published stratum using `make reproduce`. Run the dev inventory using `make bench` with both interpreters. Preserve prior result archives.
- Freeze the same split and fetch only dev files for `make bench-offline`. Local progress and request ledgers live under ignored `data/`. Use `RUN_ID=dev-name` to resume a named run or to keep a new attempt separate.
- To verify published results offline after downloading the pinned metrics, run `make fetch-g0`, `python scripts/fetch_metrics.py --dev` and `python scripts/fetch_metrics.py --test`, then `python -m scripts.verify_final` and `make render check`. These steps require no Gemini key or model calls.
- The final Gemini run is complete. The approved `research/frozen_config.json` was committed before access. Use the published rows for analysis. The held-out runner accepts only its canonical ID and resumes its checkpoint after a pause. It writes its own audit log. Do not change the frozen code or inputs to interpret held-out findings.

Check the key's project and Free Tier at [Google AI Studio](https://aistudio.google.com/projects). Use an unbilled project. Configure project-specific limits at or below the local safety caps in `.env.example`. The ledger reserves a conservative UTF-8 token ceiling before generation and counts each attempt, including failures and retries, against the date in America/Los_Angeles. The daily reset assumes midnight Pacific per [Google's rate-limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits). The runner closes the gate if tier is unconfirmed, the paid budget differs from zero, a limit is zero, or the private credential is missing. Provider rate-limit errors persist a cooldown and stop that run. Benchmark response identities include the run ID and seed, and never share application response cache entries.
