# {{res.document_data.title}}

## Problem investigation

Scheduled milestone: {{res.document_data.schedule.problem}}.

An incident may affect many downstream services. Finding the injected root-cause service requires distinguishing symptoms from candidate causes. Classical RCAEval baselines include metrics-based, trace-based, and multi-source methods. OpenRCA evaluates broader enterprise investigations over longer heterogeneous context, and recent retrieval-and-re-ranking work separates shortlist quality from ordering quality.

TracePilot measures ranking accuracy relative to a dev-selected BARO baseline, the contribution of metrics, logs and traces, and operational metrics for live calls. The narrow design holds the shortlist fixed, requires valid evidence IDs, and distinguishes misses caused by retrieval from errors inside that shortlist. The directional hypothesis is higher held-out Top-1 for the full-evidence re-ranker.

- RCAEval benchmark. [arXiv:2412.17015v5](https://arxiv.org/abs/2412.17015v5)
- Retrieval and re-ranking decomposition. [arXiv:2609.36686v2](https://arxiv.org/abs/2609.36686v2)
- OpenRCA. [ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d29b8d53678015079e1d245c023e49d2-Abstract-Conference.html)
