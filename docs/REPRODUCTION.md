# TracePilot reproduction

Use GNU Make or run the equivalent commands printed by `make -n`. On Windows set the paths to the interpreter executables explicitly.

- Runtime for the paper and application tests: Python 3.14.11. Use `make PYTHON=.venv/Scripts/python.exe setup-test`.
- Extended dev inventory runtime: Python 3.12.16. Use `make PYTHON=.venv-dev/Scripts/python.exe setup-extended-windows`.
- Legacy RCD runtime: Python 3.8.20. Use `make RCD_PYTHON=.venv-rcd/Scripts/python.exe setup-rcd`. The Make target installs the pinned upstream causal-learn overrides.
- Re-run the published stratum using `make reproduce`. Run the dev inventory using `make bench` with both interpreters. Preserve prior result archives.
- Freeze the same split and fetch only dev files for `make bench-offline`. Local progress and request ledgers live under ignored `data/`. Use `RUN_ID=dev-name` to resume a named run or to keep a new attempt separate.
- The final Gemini command requires a successful structured smoke and complete dev run with the current source and split. It writes its own audit log. Do not change the frozen code or inputs to interpret held-out findings.

Check the key's project and Free Tier at [Google AI Studio](https://aistudio.google.com/projects). Use an unbilled project and quota limits at or below the provider dashboard limits. The runner closes the gate if tier is unconfirmed, the paid budget differs from zero, or the private credential is missing. Provider rate-limit errors persist a cooldown. Benchmark runs never share application response cache entries.
