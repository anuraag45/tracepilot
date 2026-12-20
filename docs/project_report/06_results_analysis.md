# {{res.document_data.title}}

## Results and analysis

On the reserved reproduction subset of {{res.g0_reproduction.count}} cases, BARO Top-1 was {{res.g0_reproduction.measured.top1|pct}}, Top-3 was {{res.g0_reproduction.measured.top3|pct}}, and Avg@5 was {{res.g0_reproduction.measured.avg5|pct}}. The baseline inventory retained every timeout and failed or unavailable implementation. BARO was the only full-coverage dev candidate under the wall-clock limit.

| Development method | Top-1 | Top-3 | Avg@5 | Candidate Recall@5 | Conditional Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BARO (B0) | {{res.dev_deterministic.methods.B0.top1|pct}} | {{res.dev_deterministic.methods.B0.top3|pct}} | {{res.dev_deterministic.methods.B0.avg5|pct}} | {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B0.conditional_top1|pct}} |
| Rule-based fusion (B1) | {{res.dev_deterministic.methods.B1.top1|pct}} | {{res.dev_deterministic.methods.B1.top3|pct}} | {{res.dev_deterministic.methods.B1.avg5|pct}} | {{res.dev_deterministic.methods.B1.candidate_recall_at5|pct}} | {{res.dev_deterministic.methods.B1.conditional_top1|pct}} |

On {{res.dev_deterministic.count}} dev cases, B1 changed Top-1 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.estimate|pp}} (paired bootstrap interval {{res.dev_deterministic.methods.B1.paired_vs_b0.top1_delta.ci95|ci}}) and Top-3 by {{res.dev_deterministic.methods.B1.paired_vs_b0.top3_delta.estimate|pp}}. This is a deterministic development result. The common candidate recall across B0 and B1 reflects the experiment design. Conditional accuracy isolates cases where the candidate set permits a correct answer. Confidence intervals describe paired variation over the observed cases.

{{res.document_data.evaluation_state}}

{{res.document_data.test_summary}}

![Development ranking comparison](../figures/development_comparison.png)

![Development Top-1 by injected fault](../figures/development_fault_heatmap.png)
