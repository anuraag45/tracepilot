# TracePilot failure taxonomy

**Agent-proposed, human review pending.** This page defines a candidate annotation rubric. {{res.document_data.failure_summary}}

- **Shortlist miss.** The annotated service is absent from the candidates. A re-ranker cannot recover it.
- **Rank miss.** The service is present and a valid output ranks a competing service higher. Record available modalities and the strongest conflicting observation.
- **Output failure.** JSON, roster, or citation validation triggers baseline fallback. Record the validator category.
- **Evidence availability.** A required signal is absent, sparse, or discarded by the budget. Record affected signals.
- **Infrastructure interruption.** Quota or service unavailability paused the attempt. Distinguish it from a received invalid response.

The sample in `results/failure_sample.json` cycles through system and fault strata with seed 42. The labels describe observable ranking outcomes. A human reviewer should verify labels and distinguish evidence insufficiency from reasoning error.
