# {{res.document_data.title}}

TracePilot tests whether a Gemini re-ranker can improve service-level RCA using evidence from metrics, logs, and traces. The available application runs offline development replays and RCAEval-format uploads, exposes evidence for each ranked service, and exports incident reports.

**Planned release** {{res.document_data.version}}. See [STATUS.md](STATUS.md) for the verified gates.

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

The reserved RE2-TT CPU stratum reproduced the paper's rounded BARO scores on {{res.g0_reproduction.count}} cases. Measured Top-1 was {{res.g0_reproduction.measured.top1|pct}}, Top-3 was {{res.g0_reproduction.measured.top3|pct}}, and Avg@5 was {{res.g0_reproduction.measured.avg5|pct}}. Published values and differences are in [G0 JSON](results/g0_reproduction.json).

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | {{res.dev_deterministic.methods.B0.top1|pct}} | {{res.dev_deterministic.methods.B0.top3|pct}} | {{res.dev_deterministic.methods.B0.avg5|pct}} | {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B0.conditional_top1|pct}} |
| Rule-based fusion (B1) | {{res.dev_deterministic.methods.B1.top1|pct}} | {{res.dev_deterministic.methods.B1.top3|pct}} | {{res.dev_deterministic.methods.B1.avg5|pct}} | {{res.dev_deterministic.methods.B1.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B1.conditional_top1|pct}} |

{{res.document_data.dev_interpretation}}

BARO was selected because it was the only method to finish scoring the entire dev split within the recorded per-method time budget. The [baseline report](results/dev_baselines.json) and [run archive](results/baseline_runs/) retain the first attempt and targeted retries.

{{res.document_data.baseline_inventory}}

{{res.document_data.evaluation_state}}

## Reproduce

- Create a Python virtual environment and pass its interpreter path as `PYTHON` to Make. Use `make setup-test`, then `make reproduce` for the paper comparison. The application and the portable replay assets use the pinned upstream package.
- Use `make setup-extended-windows` and `make setup-rcd` with the pinned modern and legacy Python interpreters for the baseline inventory, then `make bench`. See [runtime details](docs/REPRODUCTION.md).
- Use `make bench-offline` for the deterministic development table and `make figures` for charts. Use a fresh named checkpoint when the experiment code changes.
- Use `make gemini-smoke`, then `make bench-gemini`, after confirming Free Tier and active project quotas. Resume interrupted runs with the same run ID. Commit the generated `research/frozen_config.json` after dev completes, then use `make bench-final FINAL=--final` for the single held-out run.
- Use `make test`, `make render`, and `make check` for tests, documents, and consistency checks. Use `npm --prefix app/web run smoke` while the Compose stack is running for browser verification.

The [clean-checkout audit](results/clean_checkout_audit.json) records the verified offline commands.

## Limitations

The small development set, injected RCAEval incidents, and missing Sock Shop traces limit generalization. The planned live study uses a single free-tier LLM. Paired intervals reflect case variation within the dev split. The scholarly results, source provenance, threat boundaries, and UI evidence are in [PORTFOLIO_CONTEXT.md](PORTFOLIO_CONTEXT.md) and [SECURITY.md](SECURITY.md).
