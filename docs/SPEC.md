# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

**Project:** TracePilot
**Version:** v1.0.0

## Project definition

**Problem.** Classical RCA methods for microservices rank suspect services from telemetry but make no use of cross-signal reasoning (metrics + logs + traces), and offer no explanation. LLM-only RCA over raw telemetry is unreliable and long-context heavy.

**Method under test (the "improvement").** Take the strongest classical baseline from the RCAEval suite, take its top-k candidate services (k=5), build a compact evidence package per candidate from metrics, logs and traces, and have an LLM **re-rank only among those k candidates**, citing evidence IDs. Output validity is enforced; invalid output falls back to the baseline order.

**Research questions.**
- RQ1: Does evidence-grounded LLM re-ranking improve Top-1/Top-3 service-level accuracy over the best classical baseline?
- RQ2: Which evidence types (metrics, logs, traces/topology) contribute, and for which fault types?
- RQ3: What are the cost, latency, invalid-output rate, and citation-validity rate?

**Hypothesis H1.** Re-ranking improves Top-1 over the best baseline on the held-out test split. State it, test it, report either outcome.

**In scope:** offline benchmark harness on RCAEval; re-ranker; ablations; stats; a deployable web app (**TracePilot**) that runs investigations on benchmark cases or uploaded RCAEval-format cases and produces ranked causes, evidence, dependency view, and an incident report; full docs and academic deliverables.
**Out of scope (document as future work, do NOT build):** live OpenTelemetry ingestion, auto-remediation, OpenRCA (needs 80GB disk, 32GB RAM, heavy API cost; cite as related work only), training new ML models.

**Verified facts (do not re-research; do confirm details listed in P0):**
- RCAEval: arXiv 2412.17015; code `github.com/phamquiluan/RCAEval`; data on Zenodo record 14504480. 735 failure cases from three systems (Online Boutique, Sock Shop, Train Ticket), 11 fault types, annotated root-cause service and indicator, three datasets, fifteen reproducible baselines.
- OpenRCA (Microsoft, ICLR 2025): 335 failures, 68 GB. Related work only.

The definition above is the supplied project brief. Source and dataset verification remains a P0 task. The problem statement is research motivation to qualify in the literature review.

## Protocol

- Stratify dev/test by system and fault type with a 30% dev and 70% test allocation and seed 42. Commit the split before P2 and freeze it.
- Select B0 on dev after running the available RCAEval baselines with per-method limits and recording failures. B1 adds rule-based multi-source fusion. M1 uses metrics, M2 adds logs, and M3 adds traces and topology. M4 is optional subject to remaining budget.
- After the first full dev run, permit at most two documented improvement iterations. Freeze before final testing. Keep every final-run entry in `results/test_run_log.jsonl`.
- Use RCAEval metrics and additionally report Top-1, Top-3 and Avg@5 if missing. Report three final LLM repetitions with mean and standard deviation, paired comparisons with B0, 95% bootstrap confidence intervals with 10,000 resamples, and results by system and fault type. Also report cost per case, latency, invalid-output rate and citation-validity rate.
- Sample 30 failures by strata for taxonomy review, with any sample-size limitation stated. Label the taxonomy “agent-proposed, human review pending”.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Service health |
| GET | `/cases` | List cases |
| POST | `/cases` | Upload a validated, size-limited RCAEval-format ZIP |
| POST | `/cases/{id}/investigate` | Enqueue an investigation |
| GET | `/investigations/{id}` | Retrieve status and results |
| GET | `/investigations/{id}/report` | Retrieve Markdown or HTML |
| GET | `/benchmark/results` | Retrieve measured benchmark results |

## Glossary

- **Case** means one telemetry incident. Benchmark cases include an annotated root-cause service.
- **Candidate** means a service in the baseline shortlist.
- **Evidence ID** means the stable identifier `E-<service>-<n>` for a packaged observation.
- **Fallback** means the original baseline order, used when re-ranking is unavailable or invalid.
- **Production-ready** refers only to the engineering checklist in the master build prompt.

## CIE schedule and exhibition

| Milestone | Date in 2027 |
| --- | --- |
| Pre-project discussion | 9 January |
| Problem investigation | 19–22 January |
| Progress report 1 | 13 February |
| Progress report 2 | 27 February |
| Initial project file | 13 March |
| ESE exhibition | First week of May |
