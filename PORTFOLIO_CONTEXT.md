# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot is a B.Tech project that combines a reproducible RCAEval experiment with a local incident investigation workspace. The project uses a fixed service shortlist to measure whether adding telemetry evidence helps a re-ranker.

[Open the static replay](https://tracepilot-replay.vercel.app) to inspect recorded dev rankings without sending data to a server or invoking Gemini.

## Implementation

The Next.js workspace calls FastAPI through a same-origin proxy. FastAPI validates uploaded incident ZIPs and enqueues jobs through Redis and RQ. PostgreSQL stores cases, investigations, rankings, evidence, reports, and model call summaries. Alembic initializes the schema on startup. Reports link ranked services to stable evidence IDs. The worker uses a deterministic evidence fusion mode offline, with optional structured Gemini generation for explicitly enabled uploaded cases. Live experiments use a separate SQLite checkpoint with independent repetitions.

## Research methodology and verified results

The held-out split stays frozen. The published reproduction uses a reserved RE2-TT CPU stratum. Dev methods have a shared case denominator for B0 selection. BARO was the only full-coverage method under the run budget. All alternatives and retry outcomes are in [dev_baselines.json](results/dev_baselines.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | 31.17% (n=77) | 93.51% (n=77) | 79.48% (n=77) | 94.81% (n=77) | 32.88% (n=73) |
| Rule-based fusion (B1) | 32.47% (n=77) | 90.91% (n=77) | 78.18% (n=77) | 94.81% (n=77) | 34.25% (n=73) |

On 77 dev cases, rule-based fusion showed no measurable benefit. Top-1 changed by +1 case and +1.30 percentage points (95% paired interval, n=77, [-6.49, +9.09] percentage points). Top-3 changed by -2 cases and -2.60 percentage points (95% paired interval, n=77, [-6.49, +0.00] percentage points). Candidate Recall@5 changed by 0 cases. Avg@5 changed by -1.30 percentage points (95% paired interval, n=77, [-3.90, +1.04] percentage points). Candidate Recall@5 measures whether re-ranking can reach the annotated service. Conditional Top-1 evaluates the subset with that service present.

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

The dev checkpoint contains 1,155 of 1,155 planned responses. HTTP 503 affected 246 requests (17.53%, n=1403 dev attempts). Retries recovered 248 failed attempts across all error types. This is a request-level snapshot. Failed requests do not count as incorrect rankings.

Across 178 held-out cases, M3P3 ranked the true service first in 69.10% of cases versus 26.97% for BARO. The preregistered hypothesis of improved Top-1 accuracy was supported.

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

## Screenshots

The following captures come from a real local Docker Compose replay.

![TracePilot case library](docs/screenshots/cases.png)

![TracePilot timeline, candidate ranks, and evidence](docs/screenshots/investigation.png)

![TracePilot measured benchmark comparison](docs/screenshots/benchmark.png)

## Known limitations

- The benchmark contains injected incidents. Generalization to operational incidents is unmeasured.
- Fault injection time is supplied. Trace availability differs by system.
- BARO's shortlist imposes an upper bound on re-ranking. A valid citation ID does not verify entailment.
- The small development set and a single planned free-tier LLM limit the study. Free-tier quota and confirmed project access govern live evaluation. The local workspace has a single trust boundary with no user accounts.
- Final academic formatting, identity details and signatures are supplied by the university and student. [Human checklist](docs/HUMAN_TODO.md)
