# {{res.document_data.title}}

## Testing

Python line coverage measured for the application and research modules was {{res.coverage.line_rate|pct}} ({{res.coverage.lines_covered}} covered lines of {{res.coverage.lines_valid}}). Checks include deterministic split construction, service-level ranking and confidence intervals, fixed-roster response validation, free-tier gating and quota handling with fixtures, archive validation, API responses, persisted replay, and report retrieval.

The browser smoke tests drive a real local Compose workspace through case selection, queuing, evidence display, report download, and benchmark navigation. A separate replay checks the absence of traces. The consistency check compares the documented endpoints with OpenAPI and verifies frozen split counts, version, milestone dates, and generated documentation.
