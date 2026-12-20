# {{res.document_data.title}}

## Introduction

Faults in a microservice can alter telemetry across several dependencies. A useful analyst-facing RCA result orders possible causes and shows which observations support each choice. This study evaluates a controlled LLM re-ranking step using candidates supplied by BARO. Primary outcome is held-out Top-1 service accuracy. Secondary outcomes include Top-3, Avg@5, candidate recall, conditional accuracy, response validity, and runtime cost.

The app supports offline investigation of benchmark replays and RCAEval-format local uploads. Scope covers an injected-fault benchmark and does not support claims about generalization to operational incidents.
