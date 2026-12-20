# {{res.document_data.title}}

Exhibition window: {{res.document_data.schedule.ese}}.

- **Question.** Can compact evidence improve a fixed service shortlist's ordering?
- **Method.** BARO proposes candidates, evidence is assembled across telemetry, and a structured re-ranker is evaluated against BARO and rule-based fusion.
- **Demonstration.** Open a local incident replay and trace a ranked service back to its evidence and report.
- **Measured development comparison.** BARO Top-1 {{res.dev_deterministic.methods.B0.top1|pct}}. Rule-based fusion Top-1 {{res.dev_deterministic.methods.B1.top1|pct}}. Common candidate recall {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}}.
- **Interpretation.** Rule-based fusion showed no measurable benefit on the dev comparison.
- **Limits.** {{res.document_data.evaluation_state}} Applicability is restricted to the observed benchmark.

![Measured development comparison](figures/development_comparison.png)
