# TracePilot audit

## v1.0.0 release verification, 1 January 2027

The owner authorized the held-out run after the M3P3 freeze merged in [PR #7](https://github.com/anuraag45/tracepilot/pull/7) at `988bb6f`. The release branch leaves the research code, protocol, split, and frozen configuration unchanged. Historical blockers and dates below describe earlier checkouts.

- Verified the frozen source and dev report digests and staged 473 pinned Parquet files for 178 test cases. Used the new environment credential only in the runner process, with the same smoke binding and SQLite ledger. Generation used the free tier with zero paid budget.
- Ran `python -m research.experiments --mode gemini --require-final --final --run-id test-gemini` once. The [log](results/test_run_log.jsonl) records a single start and completion. Each method has 178 paired rankings. The runner also caches an offline fusion ranking internally. Only the frozen M3P3 ranking and the two specified baselines enter the comparison.
- The [ledger](results/test_requests.json) extends quota14. The test run used 179 attempts including one recovered 503. Pacific-day usage was 236 of 450 including earlier dev calls, credential failure and smoke. No paid requests. Run time was about 20 minutes 28 seconds.
- `python -m scripts.verify_final` reproduced the method summaries, paired bootstrap intervals, exact McNemar result, H1 decision and failure sample from saved rows. The progress snapshot precedes the final report's three extra fields (`selected`, `mcnemar`, `h1`). All shared fields match. M3P3 corrected 78 baseline misses and lost 3 prior hits. Of 55 Top-1 misses, 13 were shortlist misses and 42 were rank misses. The [30-case sample](results/failure_sample.json) awaits human review.
- Clean local clone of `9d043d0` with cached pinned metrics and Python 3.14.11 ran `make lint test reproduce render check` without credentials. All 91 tests passed with one Starlette TestClient deprecation warning. Git found no content changes after normalizing Windows line endings. Installed pinned figure dependencies in an isolated directory. Coverage was 1,170 of 1,611 lines.
- `npm --prefix app/web run typecheck`, `run lint`, `run build` and `audit --omit=dev` passed with zero reported production vulnerabilities. On the isolated offline Compose project `tracepilot-release-20270101`, `make up` produced five healthy services and `make smoke` passed 8 Chromium tests. Uploaded real metrics from `re2ob_checkoutservice_cpu_3` via the web proxy. The worker finished and returned both Markdown and HTML reports.
- GitHub denied a workflow edit due to OAuth scope. The existing workflow is unchanged. Its `make check` now fetches the pinned test metrics and verifies the final study offline. See [PR #8 checks](https://github.com/anuraag45/tracepilot/pull/8/checks) for hosted verification.
- University formatting, personal materials, signatures and human taxonomy review remain with the owner. Revocation of the earlier exposed key cannot be verified here. See [human inputs](docs/HUMAN_TODO.md).

## Earlier audit history

Branch `audit/tracepilot-fixes`, merged to `main` by PR #2 (squash merge, `7a3fc59`). Hosted CI was green on the branch and on `main`. Scope: run the project end to end, fix real defects, review the UI, close small gaps, and check README/STATUS claims against code and results. The research position is unchanged: the LLM re-ranking study is unfinished, H1 is untested, no gate G0-G5 was newly marked passed, and the held-out split was never opened.

Environment: Amazon Linux 2023, read-only system directories (no apt or dnf), Python 3.14.10 via `uv`, Node 24, Redis 7.2.4 built from source, SQLite database. Each tool call ran in a fresh PID namespace, so Redis, API, worker and web were started and used inside one call. No fakeredis. Python commands below take `PYTHON=$PWD/.venv/bin/python`.

## Step results

| Step | Result | Proving command |
|---|---|---|
| Create branch | PASS | `git checkout -b audit/tracepilot-fixes` |
| Setup on Python 3.11 | BLOCKED (env, documented) | `make setup-test` fails: `contourpy==1.4.0` needs Python 3.12 or newer. Now documented in README |
| Setup on Python 3.14.10 | PASS | `uv venv --python 3.14 .venv && make setup-test PYTHON=$PWD/.venv/bin/python` |
| Lint | PASS | `make lint` |
| Python tests | PASS | `make test` (84 passed on the commit that added the review follow-ups, see the last section; 29 at the audit baseline) |
| Reproduce G0 | PASS | `make reproduce`; `git diff results/g0_reproduction.json` empty |
| Dev metrics fetch | PASS | `python scripts/fetch_metrics.py --dev` (dev files only) |
| Render and check | PASS | `make render check`; `git diff` of README, PORTFOLIO_CONTEXT.md and results/document_data.json clean |
| `make check` alone on a fresh clone | FIXED (message) | Fails with "Stale or missing document" because `dist/` is gitignored. Message now says to run `make render` first |
| Web install, typecheck, lint, build | PASS | `npm --prefix app/web ci`, then `run typecheck`, `run lint`, `run build` |
| Redis | PASS | Built from source (`apt` and `dnf` unavailable); `redis-cli ping` returned PONG |
| PostgreSQL | BLOCKED | `pgserver` binaries refuse to run as root and `useradd` fails on the read-only `/etc`. The SQLite default was tested, the Postgres path was not |
| docker compose, `make up`, `make smoke` against compose | BLOCKED | No Docker daemon in the sandbox. API, worker and web were run directly against real Redis instead |
| Hosted GitHub Actions CI | BLOCKED | Not runnable in the sandbox. CI uses Python 3.14.11, this audit used 3.14.10 (3.14.11 not available from uv) |
| Migrate and seed | PASS | `alembic -c app/api/alembic.ini upgrade head`; `python -m app.api.seed` |
| Benchmark case investigation and report (md, html) | PASS | `POST /cases/{id}/investigate`, `GET .../report` |
| Real ZIP upload end to end | PASS | Dev case `re2ob_checkoutservice_cpu_3` uploaded, completed, report downloaded |
| Playwright smoke vs real stack | PASS | `npm --prefix app/web run smoke` (8 passed after the UI work) |
| Static replay build | PASS | `make static-replay`; no diff |
| Build replays (dev only) | PASS | `make build-replays`; `app/demo/replays.json` byte-identical |
| Upload edge cases (30+ hostile inputs) | PASS | Empty, garbage, zip bomb, path traversal, bad inject time, NaN, oversized and chunked bodies all rejected with 413/415/422 |
| 404/405 error shape | FIXED | Routing errors returned `{"detail"}`; now `{"error":{code,request_id}}` (`test_routing_errors_use_the_documented_error_shape`) |
| Unrankable upload reason | FIXED | Constant-metric upload now fails with `no_rankable_metrics` and the UI explains it (`test_unrankable_upload_reports_a_specific_failure_code`) |
| UI hid upload error reasons | FIXED | Labels for every upload error code (`test_web_explains_every_upload_error_code`) |
| `TRACEPILOT_UPLOAD_MB` invalid | FIXED | `abc`, `0` and negative values now fail at start with a clear message (`test_invalid_upload_limit_fails_fast_with_a_clear_message`) |
| Untracked local DB in `git status` | FIXED | `tracepilot-local.sqlite3` added to `.gitignore` |
| `requests` PYSEC-2026-2275 | FIXED | `pip-audit` on the app, test and benchmark requirements; bumped 2.32.5 to 2.33.0, re-audit clean |
| npm audit | PASS | `npm --prefix app/web audit --omit=dev`: 0 vulnerabilities |
| Origin check, CORS, rate limit 429 | PASS | Foreign Origin gets 403 before any work; the 21st write per minute gets 429 with `Retry-After: 60`; GETs unaffected |
| Redis outage | PASS | `/health` 503, writes 503 `queue_unavailable`, reads 200 |
| No worker running | PASS (note) | Investigation stays `queued`, marked `investigation_expired` after 800 s |
| Worker job timeout | PASS | Real RQ worker with a 3 s timeout on a stand-in job marks the row `failed`. Production timeout is 180 s |
| Gemini configured without key or with bad limits | PASS | Falls back to BARO (B0) with a specific reason (`missing_private_key`, `local_quota_zero`, and others), no network call |
| `LLM_PROVIDER` typo | FIXED (warning) | See Features added |
| Key-shaped strings in tree and history | PASS | Regex scan of the working tree and `git log --all -p`: no matches. `make check` runs `secret_gate` |
| From-zero rerun (fresh venv, DB, `.next`) | PASS | Same commands on a clean environment |
| UI audit, 20 screens x 3 widths | FIXED | See UI/UX section |
| Live Gemini | PASS | See Live Gemini (architect-run) |

## Decisions

- **Python version.** Minimum is 3.12 (contourpy pin). README states it. CI stays on 3.14.11.
- **`make check` and render.** Not made dependent on `make render`. CI runs `make render check` deliberately, and `check` should verify documents, not regenerate them. Improved the error message and documented the order.
- **README is generated.** The change went into `docs/templates/README.md`, then `make render`. CI's `git diff --exit-code` on README stays clean.
- **`LLM_PROVIDER` typo.** Warn and use rule-based fusion. Not auto-corrected, because `Gemini` silently starting live calls would be a surprising change, and `research/gemini.py` compares the value strictly.
- **Rate-limit keying (changed).** The limiter used `request.client.host`, so behind the Next proxy every browser shared one bucket. The key is now `client_ip(request)` in `app/api/main.py`. Trust model: `X-Forwarded-For` is ignored unless the socket peer is inside `TRACEPILOT_TRUSTED_PROXY_CIDRS` (default empty, trust nothing; an invalid CIDR stops startup). For a trusted peer the header is read right to left, trusted proxies are skipped, and the first untrusted valid IP is the client. A missing or invalid header falls back to the peer. Headers over 1024 characters are ignored. IPv6 clients collapse to /64. IPv4-mapped IPv6 addresses (`::ffff:a.b.c.d`) are converted to IPv4 before the CIDR check and bucketing. uvicorn runs with `--no-proxy-headers` in Compose so the server cannot rewrite the peer. Next forwards a client address only when `TRACEPILOT_WEB_PROXY_HOPS` is 1 or more (the entry that many positions from the right of the incoming header, valid IP only, sent as a single header); at the default 0 it forwards nothing and the UI shares one bucket as before. Known limit: Next cannot see the socket, so when it is exposed directly it cannot tell a real proxy header from a client-supplied one. Next must be unreachable except through the configured proxies (SECURITY.md); leave both settings at their defaults otherwise. Outside Compose, uvicorn needs `--no-proxy-headers` too, otherwise its default would rewrite the peer for a loopback caller. Tests: `tests/test_rate_limit.py`; reverting the key to `request.client.host` fails `test_buckets_are_per_forwarded_client`.
- **Screenshots removed from the repo.** `docs/audit-screenshots/` (120 PNGs, 7.9 MB) was deleted from the tree and gitignored. The images were captured, then removed from the repo to keep history small. They are not attached anywhere (PR attachments could not be created: GitHub's REST API cannot upload images to PR comments). The script `app/web/e2e/audit-shots.mjs` stays so the set can be regenerated. Earlier commit `6bb2473` still holds them in history.
- **`GET /investigations/{id}` writes** on expiry. Left as is.
- **Odd column names** in an upload (e.g. `[x](http://e.x)_mem`) fail with generic `investigation_failed`. Contrived, left.
- **`requirements-rcd-windows.txt` pins `requests 2.32.4`.** Not bumped. It targets a Python 3.8 environment, and the audited fix (2.33.0) is not installable there. It is not used by the app or CI. `results/backend_installed_packages.json` is a historical image snapshot and still lists 2.32.5.
- **UI design.** Kept the existing look. Only broken layout, states and accessibility were fixed.
- **Benchmark-source cases** always use rule-based fusion by design (`choose()` in `app/worker/main.py`). Gemini applies only to uploaded cases.

## Features added

| Feature | Gap closed | Test |
|---|---|---|
| `provider()` in `app/worker/main.py` warns on any `LLM_PROVIDER` other than `none` or `gemini` and uses rule-based fusion | A value such as `Gemini` or `gemni` was silently treated as `none`, so a user expecting live re-ranking got rule-based results with no explanation | `test_unrecognised_llm_provider_is_logged_and_falls_back`, `test_recognised_llm_provider_is_silent` in `tests/test_api.py` |
| Python 3.12 minimum and the render-before-check order in README (via `docs/templates/README.md`), clearer `make check` message in `scripts/render_docs.py` | Setup on 3.11 failed deep in a pinned dependency and `make check` failed with no hint on a fresh clone | Verified with `make render check`; CI's generated-file diff clean |

## UI/UX

Before and after screenshots (20 screens at 375, 768 and 1440 px, 60 per set) were captured by `app/web/e2e/audit-shots.mjs`. The images were captured, then removed from the repo to keep history small. They are not attached to the PR or stored anywhere else. Regenerate them with `app/web/e2e/audit-shots.mjs <out-dir>` (needs `make static-replay` for the replay page, and the API, worker and web app running); write to a path outside `docs/audit-screenshots/`, which is gitignored. Complete investigations are real runs (`LLM_PROVIDER=none`, real Redis and worker). Empty, error, running and failed states come from intercepted `/backend` responses.

| Finding (before) | Fix |
|---|---|
| Cases page overflowed horizontally (254 px at 375, 43 px at 768): the `sr-only` Actions header escaped the scroll wrapper | `.scroll-table{position:relative}` |
| Default unstyled 404 | `not-found.tsx` with a way back |
| Unknown or failed investigation had no way out and a misleading title | "Investigation unavailable", alert linking to Cases |
| Failed unrankable upload gave only "retry" | Specific explanation |
| Upload errors unexplained | Message per API code |
| Dependency graph names broke mid-word at 375 | Stacked layout below 700 px |
| Loading state showed an empty table | Status row |
| Focus ring about 3:1 on white | `#0b6fa4`, light ring on the dark rail |
| Scrollable tables not keyboard reachable, ambiguous "Investigate" buttons, silent evidence panel | `tabIndex`, `role=region`, `aria-label`, `aria-live=polite` |

Unchanged: the static replay page and the benchmark page had no layout break at any width.

E2E checks added in `app/web/e2e/replay.spec.ts`: no overflow at 375, every button named, keyboard-operable ranking, filter label and empty state, 404 and unknown-investigation recovery.

## README and STATUS claims against code and results

README numbers are rendered from `results/*.json` and `make check` (consistency_check) passes, so they match the committed results. The items below are not supported by what could be verified here.

| Claim | Where | Finding |
|---|---|---|
| "recorded 26 Python tests and 2 browser tests" | README, from `results/clean_checkout_audit.json` | Historical count for commit `da58431`. The suite now has 84 Python tests (see the final section for the commit) and 8 Playwright tests. The sentence says it describes the audited revision, so it is accurate but stale. The JSON is a record of a past audit and was not edited |
| "Last check passed ruff and 29 pytest tests" | STATUS.md | Stale. 84 tests now. STATUS.md now marks the 29 as the count at that handoff |
| Quick start `make up` then open localhost:3000 | README | Not verifiable here (no Docker daemon). The same stack ran without Docker (uvicorn, RQ worker, `next start`, Redis) and the flow works. The Compose files and images were not built |
| "P3 application and offline replays verified in Compose and Playwright", "Compose startup ... passed" | STATUS.md | Compose part not reproduced here. Playwright part reproduced against a non-Docker stack |
| "G4 checks passed locally, with hosted CI still unverified" | STATUS.md | Local checks reproduced. Hosted CI still unverified. CI pins Python 3.14.11, this audit used 3.14.10 |
| "G3 passed with the offline app and report flow" | STATUS.md | App and report flow reproduced (SQLite, no Docker). PostgreSQL path unverified |
| G0 and G1 "remain passed" | STATUS.md | G0 reproduced (`make reproduce`, no diff). G1 (split and dev baselines) not re-run beyond the dev metric fetch and `make check` |
| G2 open, G5 pending, release tag withheld | STATUS.md | Consistent with code and results. This audit did not change any gate |
| Public replay "has no upload endpoint, backend connection or live model calls" | README | Supported: `replay/index.html` has no network fetch and its footer says "No uploads or model calls". The local workspace, in contrast, can call Gemini for uploads when configured |
| "The default Compose configuration runs without model calls" | README | Consistent with `LLM_PROVIDER=none` in `.env.example` and the code path. Compose itself not run |
| Free-tier runner reserves quota before each attempt, Pacific reset, backoff, checkpointing | README | Code is present (`Gemini.reserve` in `research/gemini.py`, quota tests in `tests/test_gemini.py`). The 450-request daily cap and the "401 of 1,155 responses" figure come from committed results and were not re-measured. README now states that 401 is stale (748 of 1,155 in `results/llm_progress.json`) |
| "Free tier" status of the key | README, STATUS | The project's free-tier status is a user attestation (`GEMINI_FREE_TIER_ONLY`), not something code can verify |
| Dev checkpoint rows, 48 HTTP 503 failures | README | From `results/failure_analysis.json`; not regenerated here |
| Python version | README, REPRODUCTION | README did not state a minimum. Now says 3.12 or newer. `docs/REPRODUCTION.md` still describes Windows paths and 3.14.11 |

## Live Gemini (architect-run, key via env var only)

The architect ran these with a key supplied through the environment. The key is not recorded anywhere.

| Step | Result | Detail |
|---|---|---|
| Live: key accepted | PASS | GET /v1beta/models/gemini-3.5-flash-lite with x-goog-api-key -> HTTP 200 (key not recorded) |
| Live: structured smoke | PASS | `LLM_PROVIDER=gemini LLM_MODEL=gemini-3.5-flash-lite LLM_BUDGET_USD=0 GEMINI_FREE_TIER_ONLY=true python -m research.experiments --smoke --data data/app` -> "Gemini accepted the one-candidate structured smoke request." (results/llm_smoke.json overwritten by the run was restored to the committed version) |
| Live: upload investigation | PASS | real dev case re2ob_checkoutservice_cpu_3 zip uploaded to POST /cases, POST /cases/{id}/investigate with worker env above: state=completed, mode "Gemini evidence re-ranking (M3)", ranking [checkoutservice, redis, adservice, emailservice, shippingservice], 15 evidence items, ground truth checkoutservice (single case, anecdotal; not a metric). llm_calls row: status ok, input_tokens 1365, output_tokens 461, latency 1485 ms, cost 0.0 |
| Live: repeat run cache | PASS | second identical investigation: llm_calls cached=1 (Redis response cache), no new request |
| Not run | BLOCKED-by-design | dev ablation resume (make bench-gemini) and held-out run: research protocol, not audit; G2 stays open; no gate marked passed |

Note: benchmark-source cases (Online Boutique etc.) always use rule-based fusion by design (app/worker/main.py choose()); Gemini applies only to uploaded cases.

## Branch and commits

Branch `audit/tracepilot-fixes`, base `1067274`. Merged by PR #2 as squash commit `7a3fc59`. The commits below are the branch history before the squash.

| Commit | Summary |
|---|---|
| `dfbe171` | fix: upgrade requests to 2.33.0 for PYSEC-2026-2275 |
| `fb32417` | fix: uniform routing errors, validate upload limit, explain upload and unrankable-case failures |
| `0a8dd73` | fix: UI audit fixes for overflow, 404, error states, labels and focus; add e2e checks |
| `6bb2473` | docs: before and after UI audit screenshots (20 screens x 375/768/1440) |
| `30c2654` | feat: warn on unrecognised LLM_PROVIDER, document Python 3.12 minimum and render-before-check |
| `cb89feb` | docs: AUDIT.md |

Rate-limit and docs follow-up (measured on the final tree): `ruff check app research scripts tests` clean, `pytest -q` 73 passed (63 before, 10 new in `tests/test_rate_limit.py`), `render_docs` then `consistency_check`, `dev_effects --check` and `secret_gate` pass with no generated-file diff, `npm --prefix app/web run typecheck`, `run lint` and `run build` pass, Playwright smoke 8 passed against a non-Docker stack (Redis, uvicorn, RQ worker, `next start`, `LLM_PROVIDER=none`). Docker was not available, so Compose changes (`--no-proxy-headers`, new env vars) were not built.

| Commit | Summary |
|---|---|
| `7f736f7` | fix: per-client rate limiting behind the Next proxy with trusted-proxy-only forwarded IP |
| `5aab15d` | chore: re-render document data for new env names |
| this docs commit | docs: remove audit screenshots from the repo, update AUDIT.md and stale counts |

## Dev ablation resumption (2026-12-30)

Decision log entry.

- **Restore approach:** local ignored state was lost with the old machine. `scripts/restore_checkpoint.py` now restores from the latest committed export set by default (`--prefix`, default `dev-gemini-quota03`: 900 ledger rows, 748 raw dev rows plus derived fusion rows) and checks that quota01 is a prefix of quota02, which is a prefix of quota03 (ledgers), and that earlier row sets appear unchanged in later ones. Rows are stored as exported, so no computed outcome changes; output is counts only.
- **Rotation gate deviation:** `scripts/rotation_gate.py` needs the lost `data/gemini_smoke.json` with the old key binding, so it was not run. A normal structured smoke with the new key passed (1 counted attempt) and the restored config is bound to the new key hash. The key was only passed through `LLM_API_KEY`.
- **failure_analysis not regenerated:** `scripts/failure_analysis.py` asserts original checkpoint insertion order, which restored rows cannot reproduce. `results/failure_analysis.json` is as of 2026-12-20 (449 attempts). Aggregate errors for 2026-12-30 come from the ledger: 101 HTTP 503 and 1 HTTP 429 among 450 attempts (149 and 1 of 900 cumulative).
- **Cap and counting policy:** 450 attempts per Pacific day, every attempt counts (smoke, successes, 503, 429). 450 of 450 used on 2026-12-30; next reset 2026-12-31 00:00 America/Los_Angeles (08:00 UTC).
- **Scope:** dev only, 748 of 1,155 responses (347 new). Nothing held-out was run. G2 and G5 are not passed. No freeze was committed because dev is incomplete, and no tag was created. The approval gate before any freeze remains.
- **Verification:** `ruff check` clean, `pytest -q` 80 passed (78 before this change, 2 new in `tests/test_restore_checkpoint.py` for earlier-row mismatch and `--prefix`).

## Review follow-up (2026-12-30)

- **IPv4-mapped IPv6:** `parse_ip` in `app/api/main.py` converts `::ffff:a.b.c.d` to IPv4 for peers and forwarded entries. Tests added in `tests/test_rate_limit.py`, including an all-trusted chain that falls back to the peer.
- **Restore ledger check:** `restore_quota` now compares every ledger row (in rowid order) and refuses on any difference, not only on count. Test added in `tests/test_restore_checkpoint.py`.
- **Next exposure and uvicorn flags:** documented in SECURITY.md. No shared-secret header was added, to keep scope small; the deployment topology is the control.
- **README staleness:** `scripts/render_docs.py` now appends a stale-figures sentence to the transport paragraph when `results/llm_progress.json` records more responses than `failure_analysis.json`. `failure_analysis.json` itself is not regenerated (needs original insertion order), so no figures were invented.
- **Provenance on restore (not changed):** the restored config keeps `key_binding` for the new key because the experiment runner compares the config exactly on resume. Adding fields would change that comparison. The deviation is recorded here and in the resumption entry above.
- **Not tested:** the Next `clientAddress` function has no TypeScript unit test (the web app has Playwright only, and route files cannot export helpers). `--no-proxy-headers` effect is not tested without Docker.
- **Redundant shortlist loop:** removed from `restore_experiment`; behavior is unchanged because the first pass covers every case with a raw row.
- **Verification (this commit):** `ruff check` clean, `pytest -q` 84 passed (80 before, 4 new: 3 in `test_rate_limit.py`, 1 in `test_restore_checkpoint.py`), `render_docs --check`, `consistency_check`, `dev_effects --check` and `secret_gate` pass. No `app/web` change, so web checks were not rerun.

## Deployment: Vercel replay served the raw template (2026-12-31)

- **Bug:** the live page at `https://tracepilot-replay.vercel.app` was byte-identical to `replay/index.html` and still contained the unfilled placeholder `const cases=/*REPLAYS*/[]`. The incident picker was empty and the console threw `Cannot read properties of undefined (reading 'payload')`.
- **Root cause:** `vercel.json` had an empty `buildCommand` and `outputDirectory` set to `replay`, so Vercel served the template directly. The real page is produced by `scripts/static_replay.py` (`make static-replay`) into `dist/tracepilot-replay/`, which is gitignored.
- **Fix:** `buildCommand` is now `python3 -m scripts.static_replay` (standard library only) and `outputDirectory` is `dist/tracepilot-replay`; `installCommand` stays empty. `replay/index.html` now shows an empty-state message when no cases are embedded instead of throwing. `tests/test_static_replay.py` runs the build and checks that the placeholder is gone, that every case in `app/demo/replays.json` is embedded, and that `vercel.json` matches the script's output.
- **Merged:** PR #3 (`a836eb6`) fixed the Vercel replay build. Hosted CI was green.
- **Live verification (after the deploy):** `https://tracepilot-replay.vercel.app` was checked with headless Playwright at 375 px and 1440 px. All 3 incidents were checked, each with the slider at start, middle and end and all 5 ranked services clicked. Result: 0 console errors, 0 failed requests, no horizontal overflow.

## Completion follow-up (2026-12-30 Pacific)

Local verification used Docker Desktop Engine 29.10.2 in an isolated Compose project, with WSL GNU Make invoking the Windows Docker and Node CLIs.

| Item | Result | Evidence |
|---|---|---|
| Compose and browser smoke | PASS | `COMPOSE_PROJECT_NAME=tracepilot-codex-audit-20261230 API_PORT=18186 WEB_PORT=13186 LLM_PROVIDER=none make up` brought all five services to healthy. `TRACEPILOT_WEB_URL=http://localhost:13186 make smoke` passed all 8 Chromium tests against that stack, including the worker-to-report flow. |
| Compose trusted proxies | PASS | The default configuration counted an invalid `POST /backend/cases` under the web container's IP. With `TRACEPILOT_WEB_PROXY_HOPS=1` and `TRACEPILOT_TRUSTED_PROXY_CIDRS` set to the web container's /32, `docker compose up -d --wait api web` enabled attribution through nginx 1.31.11. Two container clients behind nginx created separate `tracepilot:write:*` Redis counters for their socket IPs, and changing the caller-supplied forwarding value kept the same client bucket. `docker compose exec -T api` confirmed `--no-proxy-headers` in the running API command line. |
| Dev-only Gemini ablations | BLOCKED | The committed `dev-gemini-quota03.requests.json` counts 450 of 450 attempts on 2026-12-30 Pacific. The 348 successes include one smoke, and the 102 other attempts include 101 HTTP 503s and one HTTP 429. The next reset is 2026-12-31 00:00 Pacific (08:00 UTC). `LLM_API_KEY` was absent from this process environment. Zero new requests or retries were made. `results/llm_progress.json` records 748 of 1,155 responses, with M1 80, M2 81, M3 82, M3P2 82 and M3P3 82 remaining. |
| Failure analysis, generated docs, and freeze proposal | BLOCKED | Dev is incomplete. After resumption, failure analysis must account for the method-ordered restored rows because the current script assumes original SQLite insertion order. Regeneration and the proposal depend on completed dev results. The freeze then waits for the owner's explicit approval. |
| Hosted replay viewport check | Conditional | This follow-up has no changes under `replay/` or to `vercel.json`. |

The held-out evaluation, experiment freeze, release tag and gate changes remain outside this follow-up.

## Resume preparation (2026-12-30 Pacific)

- **FIXED:** Failure analysis uses the archived case-first schedule through quota02 and the repetition-first schedule thereafter. The saved quota03 data verifies 748 raw and 748 fused rankings, 898 dev attempts, 149 HTTP 503s and one HTTP 429. The total quota ledger is 900 attempts including two smokes. Both token sequences were checked against the saved rows. The published analysis will be regenerated when dev is complete.
- **FIXED:** Structured smoke now sends one metered generation request. The redundant metadata request was removed. The offline restore accepts the corresponding source digest migration only for an exact archived checkpoint with the same model, key binding and dev split.
- **FIXED:** `python -m scripts.export_dev_checkpoint --prefix <checkpoint>` archives all cumulative attempts and dev rows after a foreground chunk, including attempts without responses. It checks the previous exports and refuses to overwrite different data.
- **FIXED:** The Windows ZIP archive guard now checks the original member name because Python normalizes its parsed filename on Windows. The existing regression sends the literal member name on both Windows and Linux and still requires the same rejection.
- **Verified:** `python -m ruff check app research scripts tests` passed. `python -m pytest -q` passed all 89 tests on Windows, with one Starlette TestClient deprecation warning.
- **BLOCKED:** At the follow-up check the Pacific day was still December 30, the ledger had used 450 of 450 attempts, and `LLM_API_KEY` was absent from both the process and the Windows user/machine environment. The next device check is five minutes after the Pacific reset. The remaining 407 responses, updated reports, and freeze proposal await live resumption.

## Dev checkpoint, 31 December 2026 Pacific

**BLOCKED** — On 2026-12-31 Pacific, the runner reached `local_daily_quota` after 450 attempts (one successful smoke, 353 dev successes and 96 HTTP 503s). The next reset is 2027-01-01 00:00 Pacific (08:00 UTC). M1 needs 10 more responses and M2, M3, M3P2 and M3P3 each need 11, for 54 total. Analysis, generated docs and the freeze proposal await complete dev results.

Ran `python -m research.experiments --mode gemini --run-id dev-gemini` in foreground chunks. The cumulative `results/live_checkpoints/dev-gemini-quota11` exports at `e73ab21` contain 1,350 attempts and 1,101 raw responses with 1,101 fusion rows. Verified the first 900 attempts match quota03. No held-out evaluation or freeze.

## Dev checkpoint, 1 January 2027 Pacific

**BLOCKED** on 2027-01-01 Pacific. The first dev request returned HTTP 401 (`gemini_http_401`) despite `LLM_API_KEY` being present. Stopped after one counted attempt out of 450. Replace the credential with a working Gemini free-tier key in the environment and restart Codex before resuming. The 54 remaining responses comprise 10 for M1 and 11 each for M2, M3, M3P2 and M3P3.

The foreground run of `python -m research.experiments --mode gemini --run-id dev-gemini` added no responses. Checkpoint `dev-gemini-quota12` at `bf91bd2` preserves 1,351 cumulative attempts. `scripts.failure_analysis.audit()` verified 1,101 fusion rankings and found one pending failed attempt. Analysis publication, generated docs and the proposal await dev completion.

## Development complete on 1 January 2027 Pacific

The HTTP 401 blocker was resolved by credential rotation. The gate now keeps the process credential and refuses to run without it. The metered structured smoke passed at quota13. The foreground dev runner saved the last 54 responses at quota14 (`d382609`). The daily total was 57 attempts including the 401, one smoke and one HTTP 503.

`python -m scripts.failure_analysis` verified 1,155 fusion rankings across three repetitions. All 248 failed dev attempts were recovered. The four smoke attempts are excluded from the 1,403 dev attempts. The generated reports and [proposal](results/freeze_proposal.md) use dev results only. Automation paused pending explicit approval. No freeze, held-out run, gate advancement or tag.

## Owner-approved development freeze

The owner approved M3P3 after reviewing the development proposal. Used `freeze_dev` with the completed report and the source digest from the dev checkpoint. Verified the exact prompt, model, parameters, selection rule and report digest against the proposal. `load_freeze` accepted the committed configuration. No new provider requests, held-out evaluation, gate changes or tags.
