# TracePilot status

**Phase:** P2 live development evaluation, offline audit retained
**State:** Development evaluation paused at the corrected 450-request Pacific-day cap.

## Blocker

The user confirmed Free Tier, and the replacement credential remains privately configured in the ignored `.env`. The structured smoke passed. The original checkpoint of 18 development responses remains unchanged. The resumed run stopped cleanly with `local_daily_quota` on 20 December 2026 (Pacific). The shared ledger recorded exactly 450 attempts, including the successful smoke, 401 successful dev responses, and 48 transient HTTP 503 attempts. Known total usage is 807740 tokens. The dev plan requires 1155 generation responses, leaving 754. No held-out run began. All 401 saved fusion rankings were independently recomputed offline with no additional model calls. See `results/llm_progress.json` and `results/live_checkpoints/dev-gemini-quota02.audit.json` for counts, the complete redacted request ledger and raw saved rankings. The reset is 21 December 2026 at midnight Pacific. The old credential's revocation remains pending because authenticated Google account management is unavailable here.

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
- [x] Pre-register prompt variants, repetition seeds, score fusion, dev selection, and single held-out configuration. The implementation uses quota-limited checkpoints, paired intervals, and exact McNemar.
- [x] Verify the ignored credential path and scan historical Git objects and outputs. The scan found no Gemini-shaped strings or history matches; six key-like matches occur in installed dependencies and are documented in the redacted scan report.
- [x] Complete the live structured-output smoke.
- [x] Correct the Pacific-day quota, preserve the initial checkpoint, and verify saved raw/fusion rankings through the first corrected daily cap. The complete local suite passes with the quota tests.
- [ ] Complete the live development ablations and commit the experiment freeze.
- [ ] Run the selected frozen held-out configuration and baselines once per case, with paired comparisons, subgroup analyses and failure taxonomy.
- [x] P3 application and offline replays verified in Compose and Playwright.
- [x] P4 local lint, type-check, container builds, Python tests, coverage, and production npm dependency audit. GitHub Actions workflow configured.
- [x] P5 render the academic package with measured reproduction and development values, pending live sections clearly labeled.
- [x] Repeat the isolated-checkout audit after the latest protocol and document changes. Setup, Compose startup, baseline reproduction, tests, figures, rendering, consistency, browser smokes and real ZIP upload to report passed. The previous offline audit is preserved under `results/audit_history/`.
- [ ] Create the release tag only after the held-out evaluation and final academic results clear their gates.

## Gates

G0 and G1 remain passed. G2 is open: the structured generation smoke passed, but the dev ablations, committed freeze and held-out experiment are incomplete. G3 passed with the offline app and report flow. G4 checks passed locally, with hosted CI still unverified. G5 rendered and verified against available results; live findings and human inputs remain pending. The repeated clean-checkout offline rehearsal passed. The release tag is withheld.

**Last command:** `python -m research.experiments --mode gemini --freeze --run-id dev-gemini` paused with the Pacific-day cap reached; raw rows and ledger exported and checked.
**Resume:** After the next Pacific reset, use the same command, same ignored credential, same dev split and preregistered protocol. The SQLite checkpoint skips all completed response tuples. Do not begin held-out until dev is complete and `research/frozen_config.json` is committed. After the held-out run, regenerate final academic deliverables and repeat the clean-checkout audit before deciding whether to tag.
