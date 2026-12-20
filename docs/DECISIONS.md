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
| Retry the affected multi-source and RCD methods after correcting telemetry units and installing the official RCD overrides. | The Parquet logs use seconds and upstream log derivation expects nanoseconds. The initial and retry reports are both preserved. These corrections use input schemas and upstream installation instructions. |
| Set the candidate evidence envelope to a conservative serialized UTF-8 byte cap and preserve IDs across ablations. | This bounds text before sending it to a provider. Provider-specific token confirmation is pending. |
| Define B1 as reciprocal-rank fusion of B0, peak metric deviation, increased log errors, and increased trace errors. | The rule is deterministic, handles absent modalities, and requires no labels or LLM calls. It has not been tuned or evaluated on the held-out split. |
| Configure Gemini 3.5 Flash-Lite and fail closed for unconfirmed Free Tier. | The user authorized this text model with a strict zero-paid-API budget. A Gemini key and a metadata success do not establish its project's billing tier. |
| Keep the release gate open and ship clearly labeled development replays. | The work can be verified offline without weakening the frozen held-out protocol or relabeling B1 as an LLM result. |
| Keep the benchmark checkpoint separate from interactive Redis caching. | Benchmark repetitions must be independent provider calls. An interrupted run may resume its own completed tuples, while the interactive UI can reuse a validated response. |
| Run the local Compose rehearsal on separate loopback ports. | The workspace may already have a service using the usual ports. Default quick-start ports remain configurable. |
| Pre-register the dev prompts, distinct repetition seeds, score fusion, and selection rule in research/protocol.json. | The updated design keeps evidence-ablation comparability and fixes prompt variants before any live results. The held-out configuration will run once with an independent seed. |
| Correct the local Free Tier pacing to 12 RPM, 200000 TPM and 450 RPD, with reset at midnight Pacific. | The user clarified the project dashboard's limits and usage. The published provider documentation confirms the Pacific reset. Preserve all earlier attempts and responses, and change only transport scheduling. |
Preserve completed case-first responses and drain pending work by repetition | User requested breadth-first resumption without replay. Infer historical retry attribution by serial order and verify token alignment because ledger lacks case IDs.
Pause after the dev freeze proposal | User requires explicit approval before freezing or evaluating held-out.
Use the verified GitHub account ID and login for noreply metadata | The supplied address was a placeholder. Preserve all historical trees.
Clarify SPEC baseline wording and approval boundary | Only BARO completed the budgeted dev comparison. No protocol, hypotheses direction or ranking criteria changed.
