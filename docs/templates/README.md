# {{res.document_data.title}}

TracePilot turns microservice telemetry into a ranked shortlist of suspect services with evidence you can inspect.

- **Problem.** A slow request can leave symptoms in several services. Which service should an investigator examine first?
- **Approach.** BARO proposes candidates. A deterministic rule or an evidence-constrained Gemini prompt reorders the same shortlist.
- **Status.** The [dev ablations](results/dev_ablations.json) are complete. The owner approved [M3P3](results/freeze_proposal.md) and the [configuration](research/frozen_config.json) is frozen. Rule-based fusion showed no measurable gain on dev (n={{res.dev_effects.n}}). {{res.document_data.evaluation_state}}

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

{{res.document_data.test_summary}}

The Top-3 interval includes zero. The Top-1 gain came from Online Boutique and Sock Shop. M3P3 and BARO tied on Train Ticket. These are injected benchmark faults, and the results do not establish production performance.

[Full statistics and subgroups](results/test_ablations.json) · [Paired rankings](results/test_live_rows.json) · [Failure sample](results/failure_sample.json)

## Reproduction and development results

The reserved RE2-TT CPU stratum reproduced the paper's rounded BARO scores on {{res.g0_reproduction.count}} cases. Measured Top-1 was {{res.g0_reproduction.measured.top1|pct}}, Top-3 was {{res.g0_reproduction.measured.top3|pct}}, and Avg@5 was {{res.g0_reproduction.measured.avg5|pct}}. Published values and differences are in [G0 JSON](results/g0_reproduction.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | {{res.dev_deterministic.methods.B0.top1|pct}} | {{res.dev_deterministic.methods.B0.top3|pct}} | {{res.dev_deterministic.methods.B0.avg5|pct}} | {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B0.conditional_top1|pct}} |
| Rule-based fusion (B1) | {{res.dev_deterministic.methods.B1.top1|pct}} | {{res.dev_deterministic.methods.B1.top3|pct}} | {{res.dev_deterministic.methods.B1.avg5|pct}} | {{res.dev_deterministic.methods.B1.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B1.conditional_top1|pct}} |

{{res.document_data.dev_interpretation}}

Candidate Recall@5 counts cases where the true service is available to the re-ranker. Conditional Top-1 uses just those cases. [Per-case rankings](results/dev_deterministic_rows.json) · [Paired effects](results/dev_effects.json)

BARO was selected because it was the only method to finish scoring the entire dev split within the recorded per-method time budget. The [baseline report](results/dev_baselines.json) and [run archive](results/baseline_runs/) retain the first attempt and targeted retries.

{{res.document_data.baseline_inventory}}

## Engineering checks

The [offline clean-checkout audit](results/clean_checkout_audit.json) recorded {{res.clean_checkout_audit.python_tests}} Python tests and {{res.clean_checkout_audit.browser_tests}} browser tests, including the ZIP-to-report flow. These counts describe the audited revision.

The free-tier runner reserves quota before each attempt, including retries. It resets the daily counter at Pacific midnight, backs off on transient failures and persists completed work by run, case, configuration and repetition.

{{res.document_data.transport}} [Failure ledger](results/failure_analysis.json)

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
