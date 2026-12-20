# TracePilot status

**Phase:** P1 harness and baselines
**State:** In progress

## Upcoming dependency

The supplied Gemini key authenticated a model metadata lookup. Google returned 404 for the requested structured-text model identifier `gemini-3.8-flash-lite`, and 200 for the speech model `gemini-3.8-flash-lite-tts` and the structured-text alternative `gemini-3.5-flash-lite`. No generation request was made. Live experiments require a usable text model, a private key configuration, and an approved positive spend cap or confirmed free-tier project.

## Checklist

- [x] Inspect the workspace and check credential presence without displaying credential values.
- [x] Initialize Git and add the status, specification, decisions log, and LLM configuration example.
- [x] Confirm toolchain, available disk, runtime memory allowance, and access to upstream sources. Native GNU Make is unavailable in the agent environment.
- [x] Verify RCAEval README, paper, and dataset metadata. Record license notes and choose the primary subset.
- [x] Add the Makefile and CI skeleton.
- [x] Reproduce BARO on the RE2-TT CPU stratum and record the measured and published numbers.
- [x] Freeze and commit the stratified split before baseline fitting and LLM work.
- [x] Implement the timeout-isolated dev harness and download dev logs and traces.
- [ ] Complete the dev baseline run and select B0.
- [ ] P2 methods, ablations and final evaluation.
- [ ] P3 application and demo.
- [ ] P4 hardening.
- [ ] P5 academic deliverables.
- [ ] P6 clean-checkout rehearsal and release.

## Gates

G0 passed. See `results/g0_reproduction.json`. The service-level scores match the paper's rounded values. G1–G5 pending. No final benchmark or release tag exists.

**Last command:** `python -m research.bench --timeout 120 --jobs 6 --rcd-python <workspace-local Python 3.8>` with the pinned upstream checkout. The run is in progress.
**Resume:** Read this file and `docs/SPEC.md`, then continue P1. The workspace-local upstream clone and Python environments live under the chat workspace's `work/`.
