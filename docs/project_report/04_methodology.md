# {{res.document_data.title}}

## Methodology

The reserved reproduction stratum is outside the dev and held-out splits. The split is stratified by system and fault. B0 is chosen among baselines with complete dev coverage under the same wall-clock budget. B1 uses a fixed reciprocal-rank fusion over the baseline order, metric anomalies, log error-count changes, and span error-rate changes.

M1 sees metrics, M2 adds logs, and M3 adds available trace evidence. All use the same B0 candidates. Case paths and annotated labels stay outside the model request. The pre-registered protocol compares prompt variants and normalized BARO score fusion using distinct dev repetition seeds. The selected configuration is committed before the held-out split is evaluated once. Paired case-level bootstrap intervals and the exact McNemar test quantify the differences from B0. Candidate Recall@5 divides retrievable causes by all evaluated cases. Conditional Top-1 divides correct first-ranked services by the cases whose shortlist contained the cause.
