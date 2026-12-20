.PHONY: setup setup-extended-windows setup-rcd fetch-g0 reproduce split fetch-dev bench lint test

PYTHON ?= python
UV ?= uv
RCD_PYTHON ?= python3.8
BASELINE_JOBS ?= 6
BASELINE_TIMEOUT ?= 120
RCAEVAL_REVISION := 3c3e25f3f50a511beb777117b63ead4acb8fdf5a

setup:
	$(UV) pip install --python "$(PYTHON)" -r requirements-benchmark.txt "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"

setup-extended-windows:
	$(UV) pip install --python "$(PYTHON)" -r requirements-extended-windows.txt --extra-index-url https://download.pytorch.org/whl/cpu "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"

setup-rcd:
	$(UV) pip install --python "$(RCD_PYTHON)" -r requirements-rcd-windows.txt "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"
	"$(RCD_PYTHON)" scripts/install_rcd_overrides.py

fetch-g0:
	"$(PYTHON)" scripts/fetch_metrics.py --g0

reproduce: fetch-g0
	"$(PYTHON)" -m research.reproduce

split: fetch-g0
	"$(PYTHON)" -m research.splits

fetch-dev: split
	"$(PYTHON)" scripts/fetch_metrics.py --dev
	"$(PYTHON)" -m scripts.fetch_dev_signals

bench: fetch-dev
	"$(PYTHON)" -m research.bench --jobs $(BASELINE_JOBS) --timeout $(BASELINE_TIMEOUT) --rcd-python "$(RCD_PYTHON)"

lint:
	"$(PYTHON)" -m ruff check research scripts tests

test:
	"$(PYTHON)" -m pytest -q
