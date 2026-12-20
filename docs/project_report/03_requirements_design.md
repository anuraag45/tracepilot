# {{res.document_data.title}}

## Requirements and design

The system accepts a stored development case or a validated archive, queues analysis, renders an anomaly timeline and ranked candidates, and exports Markdown or HTML. It hides topology for cases without traces. Evidence remains linked to stable IDs and missing inputs remain visible to the analyst.

Next.js calls a same-origin proxy backed by FastAPI. PostgreSQL stores cases, investigations, candidates, evidence, reports, and model calls. Redis runs the RQ queue and caches valid interactive model responses. Workers build candidate evidence independently of HTTP handling. The offline path uses deterministic fusion and exercises the same queue, persistence, and report paths as an uploaded case.
