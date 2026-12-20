.PHONY: setup fetch-g0 reproduce split lint

PYTHON ?= python
UV ?= uv
RCAEVAL_REVISION := 3c3e25f3f50a511beb777117b63ead4acb8fdf5a

setup:
	$(UV) pip install --python "$(PYTHON)" -r requirements-benchmark.txt "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"

fetch-g0:
	"$(PYTHON)" scripts/fetch_metrics.py --g0

reproduce: fetch-g0
	"$(PYTHON)" -m research.reproduce

split: fetch-g0
	"$(PYTHON)" -m research.splits

lint:
	"$(PYTHON)" -m ruff check research scripts
