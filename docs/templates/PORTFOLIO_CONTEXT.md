# {{res.document_data.title}}

TracePilot is a B.Tech project that combines a reproducible RCAEval experiment with a local incident investigation workspace. The project uses a fixed service shortlist to measure whether adding telemetry evidence helps a re-ranker.

## Implementation

The Next.js workspace calls FastAPI through a same-origin proxy. FastAPI validates uploaded incident ZIPs and enqueues jobs through Redis and RQ. PostgreSQL stores cases, investigations, rankings, evidence, reports, and model call summaries. Alembic initializes the schema on startup. Reports link ranked services to stable evidence IDs. The worker uses a deterministic evidence fusion mode offline, with optional structured Gemini generation for explicitly enabled uploaded cases. Live experiments use a separate SQLite checkpoint with independent repetitions.

## Research methodology and verified results

The held-out split stays frozen. The published reproduction uses a reserved RE2-TT CPU stratum. Dev methods have a shared case denominator for B0 selection. BARO was the only full-coverage method under the run budget. All alternatives and retry outcomes are in [dev_baselines.json](results/dev_baselines.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | {{res.dev_deterministic.methods.B0.top1|pct}} | {{res.dev_deterministic.methods.B0.top3|pct}} | {{res.dev_deterministic.methods.B0.avg5|pct}} | {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B0.conditional_top1|pct}} |
| Rule-based fusion (B1) | {{res.dev_deterministic.methods.B1.top1|pct}} | {{res.dev_deterministic.methods.B1.top3|pct}} | {{res.dev_deterministic.methods.B1.avg5|pct}} | {{res.dev_deterministic.methods.B1.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B1.conditional_top1|pct}} |

On {{res.dev_deterministic.count}} dev cases, B1 changed Top-1 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.estimate|pp}} (paired bootstrap interval {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.ci95|ci}}) and Top-3 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top3_delta.estimate|pp}}. This is a deterministic development result. Candidate Recall@5 measures whether re-ranking can reach the annotated service. Conditional Top-1 evaluates the subset with that service present.

{{res.document_data.evaluation_state}} No live conclusions about cost, latency, citation validity, or evidence ablations follow from the deterministic results.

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
