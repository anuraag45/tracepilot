# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot turns microservice telemetry into a ranked shortlist of suspect services with evidence you can inspect.

- **Problem.** A slow request can leave symptoms in several services. Which service should an investigator examine first?
- **Approach.** BARO proposes candidates. A deterministic rule or an evidence-constrained Gemini prompt reorders the same shortlist.
- **Status.** The LLM reranking study is unfinished. Rule-based fusion showed no measurable gain on dev (n=77). Held-out evaluation has not started. H1 remains untested.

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

The [split](data/splits.json) is fixed. Configuration selection uses development data only. The [registered protocol](research/protocol.json) varies metrics, logs, traces and prompt wording across independent seeds. Score fusion reuses the corresponding saved ranking without another request. A proposed configuration requires approval before freezing. The plan is one held-out evaluation with paired bootstrap intervals for Top-1, Top-3 and Avg@5 and an exact McNemar test for Top-1 against BARO.

## Measured results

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
| baro | completed | 77 / 77 | — |
| causalrca | timeout | 0 / 77 | — |
| circa | timeout | 2 / 77 | — |
| e_diagnosis | timeout | 18 / 77 | — |
| easyrca | timeout | 0 / 77 | — |
| microcause | timeout | 0 / 77 | — |
| mscred | timeout | 0 / 77 | — |
| rcd | timeout | 1 / 77 | — |
| run | timeout | 0 / 77 | — |
| microrank | timeout | 0 / 77 | — |
| tracerca | timeout | 27 / 77 | missing_modality: 29 |
| pdiagnose | unavailable | 0 / 77 | unavailable: 1 |
| mmbaro | timeout | 11 / 77 | — |
| mmcirca | timeout | 6 / 77 | — |
| mmrcd | timeout | 0 / 77 | — |

Earlier run outcomes with recorded errors or unavailability:
- Run `20261220T132058503640Z`: rcd: error (77), pdiagnose: unavailable (1), mmbaro: error (8), mmcirca: error (11), mmrcd: error (21).
- Run `20261220T132648255548Z`: pdiagnose: unavailable (1).

## Engineering checks

The [offline clean-checkout audit](results/clean_checkout_audit.json) recorded 26 Python tests and 2 browser tests, including the ZIP-to-report flow. These counts describe the audited revision.

The free-tier runner reserves quota before each attempt, including retries. It resets the daily counter at Pacific midnight, backs off on transient failures and persists completed work by run, case, configuration and repetition.

The dev checkpoint contains 401 of 1,155 planned responses. HTTP 503 affected 48 requests (10.69%, n=449 dev attempts). Retries recovered 48 failed attempts across all error types. This is a request-level snapshot. Failed requests do not count as incorrect rankings. These figures are stale: results/llm_progress.json later records 748 of 1,155 responses, and the failure ledger was not regenerated because it needs the original checkpoint insertion order. [Failure ledger](results/failure_analysis.json)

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
- The [live evaluation procedure](docs/REPRODUCTION.md) is separate from offline reproduction and requires an approved free-tier project.
- Use `make test`, `make render`, and `make check` (run `make render` first, because `make check` reads the documents it writes to `dist/`) for tests, documents, and consistency checks. Use `npm --prefix app/web run smoke` while the Compose stack is running for browser verification.

The [clean-checkout audit](results/clean_checkout_audit.json) records the verified offline commands.

## Limitations

The small development set, injected RCAEval incidents, and missing Sock Shop traces limit generalization. The planned live study uses a single free-tier LLM. Paired intervals reflect case variation within the dev split. The scholarly results, source provenance, threat boundaries, and UI evidence are in [PORTFOLIO_CONTEXT.md](PORTFOLIO_CONTEXT.md) and [SECURITY.md](SECURITY.md).
