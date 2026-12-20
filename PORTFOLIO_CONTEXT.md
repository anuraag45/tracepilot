# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot is a B.Tech project that combines a reproducible RCAEval experiment with a local incident investigation workspace. The project uses a fixed service shortlist to measure whether adding telemetry evidence helps a re-ranker.

## Implementation

The Next.js workspace calls FastAPI through a same-origin proxy. FastAPI validates uploaded incident ZIPs and enqueues jobs through Redis and RQ. PostgreSQL stores cases, investigations, rankings, evidence, reports, and model call summaries. Alembic initializes the schema on startup. Reports link ranked services to stable evidence IDs. The worker uses a deterministic evidence fusion mode offline, with optional structured Gemini generation for explicitly enabled uploaded cases. Live experiments use a separate SQLite checkpoint with independent repetitions.

## Research methodology and verified results

The held-out split stays frozen. The published reproduction uses a reserved RE2-TT CPU stratum. Dev methods have a shared case denominator for B0 selection. BARO was the only full-coverage method under the run budget. All alternatives and retry outcomes are in [dev_baselines.json](results/dev_baselines.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | 31.17% | 93.51% | 79.48% | 94.81% | 32.88% |
| Rule-based fusion (B1) | 32.47% | 90.91% | 78.18% | 94.81% | 34.25% |

On 77 dev cases, B1 changed Top-1 by +1.30 percentage points (paired bootstrap interval [-6.49, +9.09] percentage points) and Top-3 by -2.60 percentage points. This is a deterministic development result. Candidate Recall@5 measures whether re-ranking can reach the annotated service. Conditional Top-1 evaluates the subset with that service present.

The held-out Gemini evaluation is pending. H1 remains untested. No live conclusions about cost, latency, citation validity, or evidence ablations follow from the deterministic results.

## Screenshots

The following captures come from a real local Docker Compose replay.

![TracePilot case library](docs/screenshots/cases.png)

![TracePilot timeline, candidate ranks, and evidence](docs/screenshots/investigation.png)

![TracePilot measured benchmark comparison](docs/screenshots/benchmark.png)

## Known limitations

- The benchmark contains injected incidents. Generalization to operational incidents is unmeasured.
- Fault injection time is supplied. Trace availability differs by system.
- BARO's shortlist imposes an upper bound on re-ranking. A valid citation ID does not verify entailment.
- Free-tier quota and confirmed project access govern live evaluation. The local workspace has a single trust boundary with no user accounts.
- Final academic formatting, identity details and signatures are supplied by the university and student. [Human checklist](docs/HUMAN_TODO.md)
