# {{res.document_data.title}}

## Initial project file

Scheduled milestone: {{res.document_data.schedule.initial}}.

The project pairs an RCAEval ranking study with a Next.js and FastAPI investigation workspace. BARO proposes candidate services. The evidence packager derives compact observations, and a response validator requires each shortlisted service exactly once and valid evidence references. The rule-based B1 comparison runs locally.

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | {{res.dev_deterministic.methods.B0.top1|pct}} | {{res.dev_deterministic.methods.B0.top3|pct}} | {{res.dev_deterministic.methods.B0.avg5|pct}} | {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B0.conditional_top1|pct}} |
| Rule-based fusion (B1) | {{res.dev_deterministic.methods.B1.top1|pct}} | {{res.dev_deterministic.methods.B1.top3|pct}} | {{res.dev_deterministic.methods.B1.avg5|pct}} | {{res.dev_deterministic.methods.B1.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B1.conditional_top1|pct}} |

On {{res.dev_deterministic.count}} dev cases, B1 changed Top-1 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.estimate|pp}} (paired bootstrap interval {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.ci95|ci}}) and Top-3 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top3_delta.estimate|pp}}. This is a deterministic development result. {{res.document_data.evaluation_state}} Engineering coverage is {{res.coverage.line_rate|pct}} for the measured Python application and research modules. Future work includes independently repeated held-out calls, expanded benchmark coverage, deployment authentication and full evaluation of grounded explanations.
