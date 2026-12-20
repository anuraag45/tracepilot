# TracePilot status

**Phase:** P2 method and ablations
**State:** Blocked on live evaluation

## Blocker

The supplied Gemini key authenticated a model metadata lookup. Google returned 404 for `gemini-3.8-flash-lite` and 200 for the speech model `gemini-3.8-flash-lite-tts` and the structured-text alternative `gemini-3.5-flash-lite`. No generation request was made and the key was not written to a project file. A usable text model and private configuration are required before development evaluation. Store a replacement key in the ignored `.env` or process environment, with a configured budget or known free-tier project.

## Checklist

- [x] Inspect the workspace and check credential presence without displaying credential values.
- [x] Initialize Git and add the status, specification, decisions log, and LLM configuration example.
- [x] Confirm toolchain, available disk, runtime memory allowance, and access to upstream sources. Native GNU Make is unavailable in the agent environment.
- [x] Verify RCAEval README, paper, and dataset metadata. Record license notes and choose the primary subset.
- [x] Add the Makefile and CI skeleton.
- [x] Reproduce BARO on the RE2-TT CPU stratum and record the measured and published numbers.
- [x] Freeze and commit the stratified split before baseline fitting and LLM work.
- [x] Implement the timeout-isolated dev harness and download dev logs and traces.
- [x] Complete the dev baseline run and select B0. The report records full and partial outcomes, unavailable upstream implementations, and timeouts. The pre-correction attempt is retained.
- [x] Implement and test offline evidence packaging, evidence-citation validation, and rule-based fusion. Replay one dev case using its archived B0 ranking and all available telemetry.
- [ ] Wire the provider client, cache and budget guard. Run the development ablation and freeze the experiment configuration.
- [ ] Run the held-out experiment with repeated calls, comparisons, subgroup analyses and failure taxonomy.
- [ ] P3 application and demo.
- [ ] P4 hardening.
- [ ] P5 academic deliverables.
- [ ] P6 clean-checkout rehearsal and release.

## Gates

G0 passed. The BARO service-level scores match the paper's rounded values in `results/g0_reproduction.json`. G1 passed. `results/dev_baselines.json` selects BARO as B0 because it was the only method with full dev coverage under the time budget. Ruff, unit tests and the offline evidence replay passed locally. G2–G5 are pending. The app, clean-checkout rehearsal, and release tag are pending.

**Last command:** `git status --short --branch`.
**Resume:** Read this file and `docs/SPEC.md`. Validate the configured Gemini text model without displaying its key, then continue P2 before initiating P3. The workspace-local upstream clone and Python environments live under the chat workspace's `work/`.
