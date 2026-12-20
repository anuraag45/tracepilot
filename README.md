# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot tests whether a Gemini re-ranker can improve service-level RCA using evidence from metrics, logs, and traces. The available application runs offline development replays and RCAEval-format uploads, exposes evidence for each ranked service, and exports incident reports.

**Planned release** v1.0.0. See [STATUS.md](STATUS.md) for the verified gates.

## Quick start

```sh
cp .env.example .env
make up
```

Open [TracePilot](http://localhost:3000), choose **Online Boutique**, and select **Investigate**. View the timeline, switch between ranked services, and download the Markdown report. On PowerShell, use `Copy-Item .env.example .env` and `docker compose up -d --build --wait` if GNU Make is unavailable. The default Compose configuration runs without model calls.

![TracePilot investigation with measured replay telemetry](docs/screenshots/investigation.png)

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

## Measured results

The reserved RE2-TT CPU stratum reproduced the paper's rounded BARO scores on 15 cases. Measured Top-1 was 46.67% (n=15), Top-3 was 80.00% (n=15), and Avg@5 was 72.00% (n=15). Published values and differences are in [G0 JSON](results/g0_reproduction.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | 31.17% (n=77) | 93.51% (n=77) | 79.48% (n=77) | 94.81% (n=77) | 32.88% (n=73) |
| Rule-based fusion (B1) | 32.47% (n=77) | 90.91% (n=77) | 78.18% (n=77) | 94.81% (n=77) | 34.25% (n=73) |

On 77 dev cases, rule-based fusion showed no measurable benefit. Top-1 changed by +1 case and +1.30 percentage points (95% paired interval [-6.49, +9.09] percentage points). Top-3 changed by -2 cases and -2.60 percentage points (95% paired interval [-6.49, +0.00] percentage points). Candidate Recall@5 changed by 0 cases. Avg@5 changed by -1.30 percentage points (95% paired interval [-3.90, +1.04] percentage points).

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

The held-out Gemini evaluation is pending. H1 remains untested.

## Reproduce

- Create a Python virtual environment and pass its interpreter path as `PYTHON` to Make. Use `make setup-test`, then `make reproduce` for the paper comparison. The application and the portable replay assets use the pinned upstream package.
- Use `make setup-extended-windows` and `make setup-rcd` with the pinned modern and legacy Python interpreters for the baseline inventory, then `make bench`. See [runtime details](docs/REPRODUCTION.md).
- Use `make bench-offline` for the deterministic development table and `make figures` for charts. Use a fresh named checkpoint when the experiment code changes.
- Use `make gemini-smoke`, then `make bench-gemini`, after confirming Free Tier and active project quotas. Resume interrupted runs with the same run ID. Commit the generated `research/frozen_config.json` after dev completes, then use `make bench-final FINAL=--final` for the single held-out run.
- Use `make test`, `make render`, and `make check` for tests, documents, and consistency checks. Use `npm --prefix app/web run smoke` while the Compose stack is running for browser verification.

The [clean-checkout audit](results/clean_checkout_audit.json) records the verified offline commands.

## Limitations

The small development set, injected RCAEval incidents, and missing Sock Shop traces limit generalization. The planned live study uses a single free-tier LLM. Paired intervals reflect case variation within the dev split. The scholarly results, source provenance, threat boundaries, and UI evidence are in [PORTFOLIO_CONTEXT.md](PORTFOLIO_CONTEXT.md) and [SECURITY.md](SECURITY.md).
