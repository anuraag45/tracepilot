# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot turns microservice telemetry into a ranked shortlist of suspect services with evidence you can inspect.

- **Problem.** A slow request can leave symptoms in several services. Which service should an investigator examine first?
- **Approach.** BARO proposes candidates. A deterministic rule or an evidence-constrained Gemini prompt reorders the same shortlist.
- **Status.** The [dev ablations](results/dev_ablations.json) are complete. The owner approved [M3P3](results/freeze_proposal.md) and the [configuration](research/frozen_config.json) is frozen. Rule-based fusion showed no measurable gain on dev (n=77). Across 178 held-out cases, M3P3 ranked the true service first in 69.10% of cases versus 26.97% for BARO. The preregistered hypothesis of improved Top-1 accuracy was supported.

## [Explore the incident replay](https://tracepilot-replay.vercel.app)

Choose a recorded development case, compare BARO positions with the rule-based ranking, then select a service to inspect the evidence IDs. The public page bundles the recorded data. It has no upload endpoint, backend connection or live model calls.

The screenshots below show the full local workspace.

![Service rankings and the incident timeline](docs/screenshots/investigation.png)
![Development benchmark comparison](docs/screenshots/benchmark.png)

## Architecture

```mermaid
flowchart LR
    Web[Next.js investigation workspace] --> Api[FastAPI]
    Api --> Pg[(PostgreSQL)]
    Api --> Queue[(Redis and RQ)]
    Queue --> Work[Investigation worker]
    Work --> Pg
    Work --> Evidence[BARO shortlist and evidence]
    Evidence --> Fusion[Deterministic fusion]
    Evidence --> Gemini[Optional Gemini]
    Api --> Data[Measured benchmark JSON]
```

- **Next.js and TypeScript** display cases, evidence, dependencies and reports.
- **FastAPI** validates local uploads and exposes investigation and benchmark endpoints.
- **Redis and RQ** queue investigations for the Python worker.
- **PostgreSQL and Alembic** persist cases, evidence, rankings and reports.
- **Python and SQLite** run the benchmark and checkpoint each response independently of the web app.

## Research design

The [split](data/splits.json) is fixed. Configuration selection uses development data only. The [registered protocol](research/protocol.json) varies metrics, logs, traces and prompt wording across independent seeds. Score fusion reuses the corresponding saved ranking without another request. The approved configuration was evaluated once per case against both baselines.

## Held-out results

| Method | Top-1 | Top-3 | Avg@5 |
| --- | ---: | ---: | ---: |
| BARO | 26.97% | 87.08% | 76.18% |
| Rule-based fusion | 25.84% | 88.20% | 74.27% |
| M3P3 | 69.10% | 88.76% | 85.17% |

Paired differences for M3P3 versus BARO across 178 cases (95% intervals from 10,000 case bootstrap samples)

- Top-1 +42.13 percentage points [+34.27, +50.00].
- Top-3 +1.69 percentage points [-0.56, +4.49].
- Avg@5 +8.99 percentage points [+6.97, +10.90].

M3P3 corrected 78 BARO Top-1 misses and lost 3 previously correct cases (exact two-sided McNemar p = 7.33229e-20).

The free-tier run used 179 attempts for 178 responses at $0.00 per case. Mean generation time including waits was 3.09 s. Invalid output rate was 0.00% and citation validity was 100.00% (n=178). Citation checks verify references. They cannot establish causality.

The true service appeared in 165 of 178 shortlists (92.70%). Within those shortlists, M3P3 achieved 74.55% Top-1 and 95.76% Top-3.

The Top-3 interval includes zero. The Top-1 gain came from Online Boutique and Sock Shop. M3P3 and BARO tied on Train Ticket. These are injected benchmark faults, and the results do not establish production performance.

[Full statistics and subgroups](results/test_ablations.json) · [Paired rankings](results/test_live_rows.json) · [Failure sample](results/failure_sample.json)

## Reproduction and development results

The reserved RE2-TT CPU stratum reproduced the paper's rounded BARO scores on 15 cases. Measured Top-1 was 46.67% (n=15), Top-3 was 80.00% (n=15), and Avg@5 was 72.00% (n=15). Published values and differences are in [G0 JSON](results/g0_reproduction.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | 31.17% (n=77) | 93.51% (n=77) | 79.48% (n=77) | 94.81% (n=77) | 32.88% (n=73) |
| Rule-based fusion (B1) | 32.47% (n=77) | 90.91% (n=77) | 78.18% (n=77) | 94.81% (n=77) | 34.25% (n=73) |

On 77 dev cases, rule-based fusion showed no measurable benefit. Top-1 changed by +1 case and +1.30 percentage points (95% paired interval, n=77, [-6.49, +9.09] percentage points). Top-3 changed by -2 cases and -2.60 percentage points (95% paired interval, n=77, [-6.49, +0.00] percentage points). Candidate Recall@5 changed by 0 cases. Avg@5 changed by -1.30 percentage points (95% paired interval, n=77, [-3.90, +1.04] percentage points).

Candidate Recall@5 counts cases where the true service is available to the re-ranker. Conditional Top-1 uses just those cases. [Per-case rankings](results/dev_deterministic_rows.json) · [Paired effects](results/dev_effects.json)

BARO was selected because it was the only method to finish scoring the entire dev split within the recorded per-method time budget. The [baseline report](results/dev_baselines.json) and [run archive](results/baseline_runs/) retain the first attempt and targeted retries.

| Method | Run outcome | Scored / dev cases | Other recorded outcomes |
| --- | --- | ---: | --- |
| baro | completed | 77 / 77 | â€” |
| causalrca | timeout | 0 / 77 | â€” |
| circa | timeout | 2 / 77 | â€” |
| e_diagnosis | timeout | 18 / 77 | â€” |
| easyrca | timeout | 0 / 77 | â€” |
| microcause | timeout | 0 / 77 | â€” |
| mscred | timeout | 0 / 77 | â€” |
| rcd | timeout | 1 / 77 | â€” |
| run | timeout | 0 / 77 | â€” |
| microrank | timeout | 0 / 77 | â€” |
| tracerca | timeout | 27 / 77 | missing_modality: 29 |
| pdiagnose | unavailable | 0 / 77 | unavailable: 1 |
| mmbaro | timeout | 11 / 77 | â€” |
| mmcirca | timeout | 6 / 77 | â€” |
| mmrcd | timeout | 0 / 77 | â€” |

Earlier run outcomes with recorded errors or unavailability:
- Run `20261220T132058503640Z`: rcd: error (77), pdiagnose: unavailable (1), mmbaro: error (8), mmcirca: error (11), mmrcd: error (21).
- Run `20261220T132648255548Z`: pdiagnose: unavailable (1).

## Engineering checks

The [offline clean-checkout audit](results/clean_checkout_audit.json) recorded 26 Python tests and 2 browser tests, including the ZIP-to-report flow. These counts describe the audited revision.

The free-tier runner reserves quota before each attempt, including retries. It resets the daily counter at Pacific midnight, backs off on transient failures and persists completed work by run, case, configuration and repetition.

The dev checkpoint contains 1,155 of 1,155 planned responses. HTTP 503 affected 246 requests (17.53%, n=1403 dev attempts). Retries recovered 248 failed attempts across all error types. This is a request-level snapshot. Failed requests do not count as incorrect rankings. [Failure ledger](results/failure_analysis.json)

## Quick start

```sh
cp .env.example .env
make up
```

Open [TracePilot](http://localhost:3000), choose **Online Boutique**, and select **Investigate**. View the timeline, switch between ranked services, and download the Markdown report. On PowerShell, use `Copy-Item .env.example .env` and `docker compose up -d --build --wait` if GNU Make is unavailable. The default Compose configuration runs without model calls.

Leave credentials blank for offline use. With the test environment installed, run `make test`. Build the standalone replay with `make static-replay` and open `dist/tracepilot-replay/index.html`.

## Reproduce

- Use Python 3.12 or newer (CI runs 3.14.11; `contourpy==1.4.0` in `requirements-figures.txt` does not install on 3.11). Create a virtual environment and pass its interpreter path as `PYTHON` to Make. Use `make setup-test`, then `make reproduce` for the paper comparison. The application and the portable replay assets use the pinned upstream package.
- Use `make setup-extended-windows` and `make setup-rcd` with the pinned modern and legacy Python interpreters for the baseline inventory, then `make bench`. See [runtime details](docs/REPRODUCTION.md).
- Use `make bench-offline` for the deterministic development table and `make figures` for charts. Use a fresh named checkpoint when the experiment code changes.
- Follow the [offline verification steps](docs/REPRODUCTION.md) to check the published numbers without a Gemini key. The frozen evaluation is complete. Do not rerun it.
- Use `make test`, `make render`, and `make check` (run `make render` first, because `make check` reads the documents it writes to `dist/`) for tests, documents, and consistency checks. Use `npm --prefix app/web run smoke` while the Compose stack is running for browser verification.

The [clean-checkout audit](results/clean_checkout_audit.json) records the verified offline commands.

## Limitations

The small development set, injected RCAEval incidents, and missing Sock Shop traces limit generalization. The study used one free-tier LLM. Paired intervals reflect case variation within each split. The scholarly results, source provenance, threat boundaries, and UI evidence are in [PORTFOLIO_CONTEXT.md](PORTFOLIO_CONTEXT.md) and [SECURITY.md](SECURITY.md).
