# TracePilot status

**Phase:** P0 setup and verification
**State:** Blocked

## Blocker

`LLM_API_KEY` is absent from the process environment, and this new repository has no private `.env`. The master prompt explicitly treats a missing credential as a hard blocker. `LLM_PROVIDER=none` is the example default for offline use and cannot produce the measured LLM results. Configure `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, and the approved `LLM_BUDGET_USD` privately in `.env` or in the environment used to run TracePilot.

## Checklist

- [x] Inspect the workspace and check credential presence without displaying credential values.
- [x] Initialize Git and add the status, specification, decisions log, and LLM configuration example.
- [ ] Confirm toolchain, disk, RAM, and access to upstream sources.
- [ ] Verify RCAEval README, paper, and dataset metadata. Record license notes and choose the primary subset.
- [ ] Add the Makefile and CI skeleton.
- [ ] Reproduce one baseline on a small subset and record the measured and published numbers with scope and discrepancy.
- [ ] P1 harness and dev baselines.
- [ ] P2 methods, ablations and final evaluation.
- [ ] P3 application and demo.
- [ ] P4 hardening.
- [ ] P5 academic deliverables.
- [ ] P6 clean-checkout rehearsal and release.

## Gates

G0–G5 pending. No benchmark ran and no release tag was created.

**Last command:** `git status --short --branch` from the repository.
**Resume:** Read this file and `docs/SPEC.md`, check that the credential is available without printing it, and continue P0 upstream and environment verification. Do not enter P1 before G0 passes.
