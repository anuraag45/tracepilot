.PHONY: setup setup-test setup-extended-windows setup-rcd fetch-g0 reproduce split fetch-dev bench bench-offline gemini-smoke bench-gemini bench-final build-replays lint test figures render check up down smoke

ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
endif

PYTHON ?= python
UV ?= uv
RCD_PYTHON ?= python3.8
BASELINE_JOBS ?= 6
BASELINE_TIMEOUT ?= 120
RUN_ID ?=
RUN_ARG = $(if $(RUN_ID),--run-id "$(RUN_ID)",)
RCAEVAL_REVISION := 3c3e25f3f50a511beb777117b63ead4acb8fdf5a

setup:
	$(UV) pip install --python "$(PYTHON)" -r requirements-benchmark.txt "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"

setup-test:
	$(UV) pip install --python "$(PYTHON)" -r requirements-test.txt -r requirements-figures.txt "RCAEval @ git+https://github.com/phamquiluan/RCAEval.git@$(RCAEVAL_REVISION)"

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

bench-offline: fetch-dev
	"$(PYTHON)" -m research.experiments $(RUN_ARG)

gemini-smoke:
	"$(PYTHON)" -m research.experiments --smoke

bench-gemini: fetch-dev
	"$(PYTHON)" -m research.experiments --mode gemini --freeze $(RUN_ARG)

bench-final:
	"$(PYTHON)" -m research.experiments --mode gemini --require-final $(if $(filter --final,$(FINAL)),--final $(RUN_ARG),)

build-replays: fetch-dev
	"$(PYTHON)" -m scripts.build_replays

lint:
	"$(PYTHON)" -m ruff check app research scripts tests

test:
	"$(PYTHON)" -m pytest -q --cov=app --cov=research --cov-report=xml:data/coverage.xml

figures:
	"$(PYTHON)" -m scripts.figures

render: figures
	"$(PYTHON)" -m scripts.render_docs

check:
ifneq ($(wildcard results/test_ablations.json),)
	"$(PYTHON)" scripts/fetch_metrics.py --test
	"$(PYTHON)" -m scripts.verify_final
endif
	"$(PYTHON)" -m scripts.consistency_check
	"$(PYTHON)" -m scripts.dev_effects --check
	"$(PYTHON)" -m scripts.secret_gate

up:
	docker compose up -d --build --wait --wait-timeout 120

down:
	docker compose down

smoke:
	npm --prefix app/web run smoke

.PHONY: static-replay
static-replay:
	$(PYTHON) -m scripts.static_replay
