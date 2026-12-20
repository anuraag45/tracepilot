# {{res.document_data.title}}

## Methodology

The reserved reproduction stratum is outside the dev and held-out splits. The split is stratified by system and fault. B0 is chosen among baselines with complete dev coverage under the same wall-clock budget. B1 uses a fixed reciprocal-rank fusion over the baseline order, metric anomalies, log error-count changes, and span error-rate changes.

M1 sees metrics, M2 adds logs, and M3 adds traces and topology. All three use the same B0 candidates. Case paths and annotated labels stay outside the model request. Under the frozen protocol, a complete final run repeats each evidence ablation independently, then uses paired case-level bootstrap intervals. Candidate Recall@5 divides retrievable causes by all evaluated cases. Conditional Top-1 divides correct first-ranked services by the cases whose shortlist contained the cause.
