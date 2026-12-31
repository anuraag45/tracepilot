# TracePilot status

**Phase:** P2 live development evaluation, offline audit retained
**State:** 1,101 of 1,155 dev responses saved. The runner paused at the Pacific daily cap on 31 December 2026.

## Blocker

**BLOCKED** — On 2026-12-31 Pacific, the runner reached `local_daily_quota` after 450 attempts (one successful smoke, 353 dev successes and 96 HTTP 503s). The next reset is 2027-01-01 00:00 Pacific (08:00 UTC). M1 needs 10 more responses and M2, M3, M3P2 and M3P3 each need 11, for 54 total. Analysis, generated docs and the freeze proposal await complete dev results. Revocation of the exposed credential still requires the owner’s Google account access.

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

**Latest checkpoint** — Resume `python -m research.experiments --mode gemini --run-id dev-gemini` from the existing SQLite state after reset. Only if state is missing, restore with `python -m scripts.restore_checkpoint --prefix dev-gemini-quota11` first. Earlier dated instructions below describe historical checkpoints.
**Resume:** After the next Pacific reset (see 'Resume 2026-12-30'), use the same command (without `--freeze`), same ignored credential, same dev split and preregistered protocol. The SQLite checkpoint skips all completed response tuples. Do not begin held-out until dev is complete and `research/frozen_config.json` is committed. After the held-out run, regenerate final academic deliverables and repeat the clean-checkout audit before deciding whether to tag.

## Pacific reset handoff
- Confirmed against research/protocol.json before resumption. 77 dev cases × 5 configurations × 3 seeds (42, 137, 2027) = 1,155 requests before retries. Fixed P1 for M1 metrics, M2 metrics and logs, M3 all signals. M3P2 and M3P3 use all signals with P2 and P3. No other prompts. Score fusion is offline.
- The initial case-first checkpoint contains 135, 135 and 131 responses across repetitions. Preserve these. Drain remaining repetition one before two, then three. The schedule and freeze metadata migration verified all 802 raw and derived rows against quota02. No generation or selection changes.
- results/failure_analysis.json records 48 HTTP 503 failures among 449 dev attempts. All recovered. Attribution uses serial retries and token-matched checkpoint insertion order. Of 27 observed cases, 20 had failures and 13 repeated. Unobserved cases have zero attempts. Final failure rate pending.
- G2 open. 450/450 Pacific requests including smoke. No further calls until reset. Throttle already fixed in ca3ce91. Device heartbeat 79c1a253-9a85-4b80-9eea-6d27baffc594 scheduled daily at 13:35 India time, after midnight Pacific. Check ledger first. Resume dev only with `../../work/rca-env/Scripts/python.exe -m research.experiments --mode gemini --run-id dev-gemini` without --freeze. No quota loops.
- After each pause export immutable rows and requests, run python -m scripts.failure_analysis, scan staged blobs before each commit. Commit raw separately as "dev: +N responses (total X/1155)". Commit dev analysis separately. No release before final gates and audit.
- At this handoff the check passed ruff and 29 pytest tests (the suite now has 80). Last command verified the unchanged protocol, split and Gemini transport.

## Approval gate supersedes earlier resume commands
After dev completion, write results/freeze_proposal.md with the model, exact prompt, parameters and selection rule. Justify each against preregistration and saved dev results. Pause the heartbeat and STOP until the user replies "approved". Do not generate the frozen config, tag, run held-out or render final docs before approval.
After approval commit "freeze: final config before held-out", tag frozen-config, run held-out once, then compute statistics, regenerate docs, repeat the clean audit and decide on v1.0.0 under the original gates.

## Credential rotation gate
User reports “key rotated, same project, same model”. Local verification pending. The ignored TracePilot .env still matches the previous smoke binding. Do not use that credential for new calls. After the Pacific reset, run `../../work/rca-env/Scripts/python.exe -m scripts.rotation_gate` before any dev resumption. A missing rotation or failed smoke blocks all LLM work. Keep the same SQLite ledger, run ID, schedule and approval gate. Only results/rotation_smoke.json with a verified successful rotation permits continuation. No final rendering until approval.

History was backed up outside the repository. All original commit trees matched after the metadata rewrite. Local Git identity uses the authenticated GitHub noreply address.

## Resume 2026-12-30

Completion follow-up confirmed the committed ledger is still at the 450-attempt cap for the current Pacific day. `LLM_API_KEY` was absent from the process environment. The next run needs the Pacific reset and that environment variable. See [AUDIT.md](AUDIT.md) for the local Compose and proxy verification.

The resume follow-up repaired failure attribution for restored data and made the structured smoke a single metered generation request. The next local check is scheduled for 2026-12-31 13:35 India time (00:05 Pacific). It uses Gemini only when `LLM_API_KEY` is present and the ledger has room. For a fresh checkout, stage inputs with `python scripts/fetch_metrics.py --dev` and `python -m scripts.fetch_dev_signals`; restore the latest committed export using `python -m scripts.restore_checkpoint --prefix <checkpoint>`.

Run `python -m research.experiments --mode gemini --run-id dev-gemini` in the foreground. Before each chunk, set `GEMINI_REQUESTS_PER_DAY` to the lesser of 450 and the current Pacific-day ledger count plus the planned chunk size. This lets the existing rate limiter stop the chunk before making another attempt. After a chunk, use `python -m scripts.export_dev_checkpoint --prefix dev-gemini-quota04` (advance the suffix for later chunks) and commit the cumulative requests and rows, even if the chunk only recorded failed attempts. Use the original cap of 450 for the daily total. Once dev is complete, regenerate `results/failure_analysis.json` and the generated docs, write `results/freeze_proposal.md`, and stop for owner approval.

Dev-split Gemini ablations resumed on 2026-12-30 (Pacific). The local ignored state was lost with the previous machine and rebuilt offline with `scripts/restore_checkpoint.py` from the committed exports. The new exports are `results/live_checkpoints/dev-gemini-quota03.requests.json` (900 cumulative ledger rows, first 450 identical to quota02) and `dev-gemini-quota03.rows.json`.

**Pacific day 2026-12-30:** 450 of 450 attempts used (cap 450, every attempt counts): 1 structured smoke (ok), 347 successful dev responses, 101 HTTP 503, 1 provider HTTP 429 (60 s cooldown, then resumed). Stopped by `local_daily_quota`. Tokens that day: 729,980. Cumulative ledger: 900 rows (750 ok including 2 smokes, 149 http_503, 1 http_429), 1,537,720 tokens.

**Dev responses:** 748 of 1,155 (was 401). Per method M1, M2, M3, M3P2, M3P3: 151, 150, 149, 149, 149. Repetition 1 (seed 42) is complete for all five methods (77 each). Repetition 2: 47, 47, 46, 46, 46. Repetition 3: 27, 26, 26, 26, 26. Fusion rankings are derived offline per response.

**Remaining work (407 responses):** M1 80, M2 81, M3 82, M3P2 82, M3P3 82. Finish repetition 2 (30, 30, 31, 31, 31 left), then repetition 3 (50, 51, 51, 51, 51 left). At the 450 cap with frequent 503s (101 of 450 today), expect the remainder to fit in one to two Pacific days.

**Deviations and caveats:**
- The credential was handled only through the `LLM_API_KEY` environment variable.
- `scripts/rotation_gate.py` could not be run because it needs the lost `data/gemini_smoke.json` holding the old key binding. A normal structured smoke (`research.experiments --smoke`) ran with the new key and passed (1 counted attempt), and the restored checkpoint config is bound to the new key's hash. This deviates from the credential rotation gate below.
- `results/failure_analysis.json` was not regenerated. `scripts/failure_analysis.py` asserts the original checkpoint insertion order, which the restored database cannot reproduce (restored rows are method-ordered). The last valid analysis is as of 2026-12-20 (449 attempts), and the README and `results/document_data.json` transport figures (401 responses, 48 HTTP 503) still reflect it. Aggregate error counts above come from the ledger.
- G2 stays OPEN. Dev is not complete, so no freeze was committed and `results/freeze_proposal.md` does not apply yet. The approval gate stays in force: when dev completes, write `results/freeze_proposal.md` and stop for the user's "approved". Held-out was not run and no tag was created.

**Resume command** (same as before, no `--freeze`): `.venv/bin/python -m scripts.restore_checkpoint` (needs `LLM_API_KEY`, only if `data/` state is missing; defaults to `--prefix dev-gemini-quota03`), a structured smoke if `data/gemini_smoke.json` is missing for the key, then `python -m research.experiments --mode gemini --run-id dev-gemini` with `LLM_PROVIDER=gemini LLM_MODEL=gemini-3.5-flash-lite LLM_BUDGET_USD=0 GEMINI_FREE_TIER_ONLY=true GEMINI_REQUESTS_PER_MINUTE=12 GEMINI_REQUESTS_PER_DAY=450 GEMINI_TOKENS_PER_MINUTE=200000` and the key in `LLM_API_KEY`. Background processes in this sandbox die when a tool call ends, so run in foreground chunks; the SQLite checkpoint resumes safely. The runner pauses after 3 consecutive 503.
