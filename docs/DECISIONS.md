# Decisions

| Decision | Reason |
| --- | --- |
| Initialize the repository in `outputs/TracePilot`. | The chat workspace started without a repository. A self-contained output keeps the deliverable accessible from the chat. |
| Stop in P0 after recording the absent LLM credential. | The operating rules explicitly classify a missing `LLM_API_KEY` as a hard blocker and require a status entry before stopping. |
| Use the pinned RE2 suite as the primary benchmark and reserve the complete RE2-TT CPU stratum for G0. | RE2 has both logs and traces in Online Boutique and Train Ticket and logs in Sock Shop. Keeping the reproduction outside dev and test prevents its measured results from influencing final evaluation. |
| Pin the RCAEval code and Parquet dataset revisions separately. | The current README recommends the compact Parquet snapshot. The original Zenodo identifier redirects to the updated archive. |
| Record Gemini as the provider and keep the experiment model unresolved. | Google returned HTTP 404 for `gemini-3.8-flash-lite`. The similarly named TTS model outputs speech, while `gemini-3.5-flash-lite` is a reachable structured-text alternative. |
| Evaluate TracePilot as a scoped empirical study and include retrieval coverage at the candidate cutoff. | RCAEval already includes classical multi-source methods and Muhammad et al. already evaluate a retrieval-and-LLM-reranking pipeline. Their results motivate measuring the shortlist ceiling separately. |
| Break B0 ties by dev Top-3, then Avg@5, then method name, and require full dev coverage for B0. | Partial results from timeouts and trace-only methods remain visible. A shared denominator makes the B0 selection fair and provides a baseline for every held-out case. |
| Allocate rounded dev quotas by largest remainder and break equal remainders with the fixed seed. | This preserves system/fault strata while meeting the overall split as closely as whole cases allow. |
