# TracePilot status

**Phase:** P2 live development evaluation, offline audit retained
**State:** Structured Gemini smoke passed. Development checkpoint ready to resume with corrected limits.

## Blocker

The user confirmed Free Tier, and the supplied replacement credential was saved privately in the ignored `.env`. Structured smoke generation succeeded using Gemini 3.5 Flash-Lite. See `results/llm_smoke.json` and `results/llm_smoke_quota.json`. The development run paused cleanly with `local_daily_quota`. It completed 18 generation responses over 19 generation attempts, including one transient HTTP 503. With the smoke attempt, the configured 20-request rolling daily limit was reached. See `results/llm_progress.json` and the redacted raw checkpoint and request ledger in `results/live_checkpoints/`. The old credential's revocation could not be performed because authenticated Google account management is unavailable in this environment.

## Fixed protocol and quota correction

The prompts below are unchanged from the committed preregistration in `research/protocol.json` and were fixed before receiving any dev responses:

- P1 uses the base instruction in `research/evidence.py`, with no appended variant instruction.
- P2 appends “Prioritize observations temporally aligned with the incident, and distinguish likely initiating services from propagated symptoms.”
- P3 appends “Compare each candidate against the others. Prefer convergent independent evidence; treat missing telemetry as unknown and avoid unsupported causal claims.”

Dev repeats use seeds 42, 137 and 2027. M1/M2/M3 use P1 with successive evidence modalities; M3P2 and M3P3 use all signals with their respective variants. Fusion is derived only from each saved response and BARO service scores. No prompts or selection criteria were changed.

The AI Studio limits reported by the user are 15 RPM, 250,000 TPM, and 500 RPD. The local safety margin is 12 RPM, 200,000 TPM and 450 RPD. Daily accounting assumes midnight Pacific in America/Los_Angeles, including daylight saving transitions, consistent with [Google's rate-limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits). All generation attempts, including failures and retries, count. The existing request ledger and raw response checkpoint are preserved.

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
- [x] Pre-register prompt variants, repetition seeds, score fusion, dev selection, and single held-out configuration. The implementation uses quota-limited checkpoints, paired intervals, and exact McNemar. No live rankings have been received.
- [x] Verify the ignored credential path and scan historical Git objects and outputs. The scan found no Gemini-shaped strings or history matches; six key-like matches occur in installed dependencies and are documented in the redacted scan report.
- [x] Complete the live structured-output smoke.
- [ ] Complete the live development ablations and commit the experiment freeze.
- [ ] Run the held-out experiment with repeated calls, comparisons, subgroup analyses and failure taxonomy.
- [x] P3 application and offline replays verified in Compose and Playwright.
- [x] P4 local lint, type-check, container builds, Python tests, coverage, and production npm dependency audit. GitHub Actions workflow configured.
- [x] P5 render the academic package with measured reproduction and development values, pending live sections clearly labeled.
- [x] Repeat the isolated-checkout audit after the latest protocol and document changes. Setup, Compose startup, baseline reproduction, tests, figures, rendering, consistency, browser smokes and real ZIP upload to report passed. The previous offline audit is preserved under `results/audit_history/`.
- [ ] Create the release tag only after the held-out evaluation and final academic results clear their gates.

## Gates

G0 and G1 remain passed. G2 is open: the structured generation smoke passed, but the dev ablations, committed freeze and held-out experiment are incomplete. G3 passed with the offline app and report flow. G4 checks passed locally, with hosted CI still unverified. G5 rendered and verified against available results; live findings and human inputs remain pending. The repeated clean-checkout offline rehearsal passed. The release tag is withheld.

**Last command:** Verified the transport-only checkpoint migration; all original live ranking rows and their response identities are unchanged. See `results/live_checkpoints/dev-gemini-quota-migration.json`.
**Resume:** Read this file and `docs/SPEC.md`. Resume the same protected dev run identifier under the corrected Pacific-day limit. Do not begin held-out until dev is complete and the selected configuration is committed.
