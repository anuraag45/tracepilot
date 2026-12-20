# TracePilot: Evaluating Evidence-Grounded LLM Re-Ranking for Microservice Root Cause Analysis

TracePilot investigates whether evidence-grounded re-ranking improves service-level root cause analysis on RCAEval. The [specification](docs/SPEC.md) defines the experimental protocol, and [STATUS.md](STATUS.md) records which gates have been verified.

## Reproduce the BARO check

From a shell with GNU Make, Git, uv, and Python 3.14 available, run:

```sh
uv venv --python 3.14.11 .venv
make PYTHON=.venv/bin/python setup reproduce
```

Use `.venv/Scripts/python.exe` as the Python path on Windows. The command downloads the public data needed for the reserved RE2-TT CPU stratum. The [JSON report](results/g0_reproduction.json) records the measured scores and published comparison.

## Run the dev baselines

With GNU Make and uv on Windows, provision the two pinned upstream runtimes:

```sh
uv venv --python 3.12.16 .venv-dev
uv venv --python 3.8.20 .venv-rcd
make PYTHON=.venv-dev/Scripts/python.exe setup-extended-windows
make RCD_PYTHON=.venv-rcd/Scripts/python.exe setup-rcd
make PYTHON=.venv-dev/Scripts/python.exe RCD_PYTHON=.venv-rcd/Scripts/python.exe bench
```

The dev runner fetches only the frozen dev split, stores method outcomes in `results/dev_baselines.json`, and retains individual run reports in `results/baseline_runs/`. Trace-only methods are applicable to cases with traces. The B0 comparison uses the full dev split. For licensing, see [NOTICE.md](NOTICE.md).
