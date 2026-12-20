# {{res.document_data.title}}

## Appendices

### Configuration

The local configuration template covers {{res.document_data.env_names}}. The example keeps Gemini disabled, caps paid spend at zero, and exposes only loopback endpoints.

### Schema and API

The relational schema holds cases, investigations, candidates, evidence, reports, and model calls. The API serves GET `/health`, GET and POST `/cases`, POST `/cases/{id}/investigate`, GET `/investigations/{id}`, GET `/investigations/{id}/report`, and GET `/benchmark/results`. The report endpoint returns Markdown by default and HTML when requested.

### Reproduction

`make reproduce` runs the published baseline reproduction. `make bench` operates on dev. `make bench-offline` builds the deterministic comparison. `make bench-final FINAL=--final` requires a complete dev freeze and configured live access. `make figures` and `make render` build measured figures and academic files. The machine-readable results remain under `results/`.
