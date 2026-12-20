# TracePilot viva preparation

1. **What is the prediction target?** The annotated root-cause service for one injected RCAEval incident.
2. **What is H1?** Full-evidence re-ranking increases held-out Top-1 over B0. {{res.document_data.evaluation_state}}
3. **Why RE2?** It provides multi-source telemetry across systems and lets the study compare evidence modalities.
4. **Why a reserved reproduction stratum?** A published comparison validates the evaluation plumbing independently of the dev/test task.
5. **Did BARO reproduce?** On {{res.g0_reproduction.count}} reproduction cases the measured scores match the published scores at displayed precision.
6. **How did you choose B0?** BARO had full development coverage within the benchmark time budget. The selection does not establish global superiority.
7. **How did you handle alternatives?** Timeouts, missing modalities, unavailable methods, and execution errors are retained with their denominators.
8. **How are splits protected?** The dev/test case lists were committed before P2 and the held-out run checks a matching freeze and records an audit event.
9. **Can repeated fault families leak structure?** Stratification balances systems and fault types, but repeated injections can share service and workload patterns. A future study can hold out grouped service–fault families.
10. **Is injection time a label leak?** The timestamp is a declared incident input. Root-cause labels, fault labels and label-bearing case IDs stay outside the provider request.
11. **Why cap the shortlist?** It bounds context and makes fixed-roster validation tractable. It also caps the strongest possible re-ranker at the retrieval rate.
12. **What is Candidate Recall@5?** The fraction of annotated services present in the BARO shortlist. Development recall was {{res.dev_deterministic.methods.B0.candidate_recall_at5|pct}}.
13. **What is conditional Top-1?** Accuracy among cases for which the true service is reachable in the shortlist.
14. **What does Avg@5 measure?** It averages service hit rates from the first cutoff through the shortlist cutoff.
15. **How are metric anomalies measured?** Compare post-injection deviations with a robust pre-injection reference and retain large deviations, direction, and onset.
16. **How is B1 computed?** Combine the baseline order with positive metric, log and trace ranks using reciprocal-rank fusion.
17. **What was the offline comparison?** On dev, BARO Top-1 was {{res.dev_deterministic.methods.B0.top1|pct}} and B1 was {{res.dev_deterministic.methods.B1.top1|pct}}. {{res.document_data.dev_interpretation}}
18. **Why retain the Top-3 loss?** It shows that promoting some correct cases to the top can coincide with dropping other correct cases below a cutoff.
19. **How is uncertainty estimated?** Resample cases and preserve paired outcomes within each case. Independent repetitions are averaged within case before resampling.
20. **How are ablations defined?** M1 receives metrics. M2 adds logs. M3 adds trace and topology observations without changing the candidate roster.
21. **How did you handle missing spans?** Leave topology empty, explain the missing signal in the app, and report trace availability as a subgroup.
22. **Why keep responses structured?** A known schema supports deterministic validation, recovery, and citation handling.
23. **What does an evidence citation prove?** The identifier exists in the submitted package. A separate review is needed to assess whether the reason is entailed.
24. **How is prompt injection addressed?** Treat logs as data, sanitize and truncate text, require a fixed candidate roster, validate evidence IDs, and keep outbound tools out of the request.
25. **How is nondeterminism handled?** Use a fixed generation temperature and independent provider calls per repetition, reporting across-run variation.
26. **What happens on quota exhaustion?** The runner persists progress and provider cooldown. A later run resumes completed method and case tuples without bypassing provider limits.
27. **Why use a queue?** It separates slow analysis from the HTTP request and lets a case expose an investigation state during work.
28. **Can the demo work offline?** Yes. Compose starts from portable development replay snapshots and renders reports without model calls.
29. **Can you deploy publicly as-is?** The current deployment is a loopback workspace with one trust boundary. Public use requires authentication and operational controls.
30. **What is the strongest conclusion available?** The baseline reproduction and deterministic dev comparison are measured. A claim about held-out LLM improvement awaits live evidence.
