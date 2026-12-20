# TracePilot status

**Phase:** P6 offline audit completed with P2 live work pending
**State:** Offline deliverables verified. P2 live study paused at the smoke gate.

## Blocker

Gemini 3.5 Flash-Lite remains the configured target. The current smoke preflight returned `missing_private_key`: the repository's ignored private `.env` is absent and no process credential is available. Free Tier status also remains unconfirmed. `results/llm_smoke.json` records the exact local error, with latency and schema validity unavailable. No provider generation or quota consumption occurred. Before resuming, provide the private configuration on disk and verify the project's Free Tier status and active quotas. No alternate model is authorized.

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
- [x] Implement and verify Gemini routing, zero-paid gating, local quota persistence, interactive caching, and independent benchmark repetitions with provider fixtures.
- [x] Measure deterministic development performance and paired intervals. Record Candidate Recall@5 and conditional ranking accuracy.
- [ ] Complete the live structured-output smoke, development ablation and experiment freeze.
- [ ] Run the held-out experiment with repeated calls, comparisons, subgroup analyses and failure taxonomy.
- [x] P3 application and offline replays verified in Compose and Playwright.
- [x] P4 local lint, type-check, container builds, Python tests, coverage, and production npm dependency audit. GitHub Actions workflow configured.
- [x] P5 render the academic package with measured reproduction and development values, pending live sections clearly labeled.
- [x] P6 repeat setup, startup, baseline reproduction, tests, rendering, consistency and browser smoke from an isolated checkout. Exercise a valid ZIP upload through the real local stack. Record the checks in `results/clean_checkout_audit.json`.
- [ ] Create the release tag only after the held-out evaluation and final academic results clear their gates.

## Gates

G0 and G1 remain passed. G2 is pending live evidence. G3 passed with the offline app and report flow. G4 checks passed locally, with hosted CI still unverified. G5 rendered and verified against available results. The clean-checkout offline rehearsal passed. Final held-out findings and the release tag are pending.

**Last command:** `git status --short --branch` after recording the clean-checkout audit.
**Resume:** Read this file and `docs/SPEC.md`. For live work, configure the verified Free Tier project privately, run `make gemini-smoke`, and resume the protected dev and held-out workflow documented in README. Research and engineering workspaces under `work/` are local helpers. The repository is self-contained for the offline demo.
