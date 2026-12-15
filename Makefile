.PHONY: help setup sync run docker-run smoke smoke-local smoke-container smoke-render \
        experiment-smoke scenario-smoke characterization-smoke test lint format format-check \
        typecheck lock-check verify check build clean demo characterize verify-characterization \
        experiment experiments analyze figures reproduce clean-results package-check smoke-research

UV_RUN := uv run --locked
MODEL := models/common/world.xml
STEPS ?= 1000
IMAGE ?= ek505-fruit-grasping
TARGET ?= runtime
PLATFORM ?=
DOCKER_PLATFORM = $(if $(strip $(PLATFORM)),--platform "$(PLATFORM)")
CONFIGS ?= $(CURDIR)/configs
RESULTS ?= $(CURDIR)/results
PYTEST_ARGS ?= -m 'not archived_transport'
RESEARCH := MUJOCO_GL=disable MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(UV_RUN) python -m experiments.research
RESEARCH_ROOT ?= $(RESULTS)/research
OUT ?= $(RESEARCH_ROOT)/$@
TREATMENT ?=
TRANSPORT ?=
DIGEST ?=
WORKERS ?= 1
SOURCES ?=
ARCHIVE_ROOT ?=
RUN ?=
RESEARCH_ARGS ?=
TRANSPORT_FLAG = $(if $(strip $(TRANSPORT)),--transport "$(TRANSPORT)")
ARCHIVE_FLAG = $(if $(strip $(ARCHIVE_ROOT)),--archive-root "$(ARCHIVE_ROOT)")

help:
	@echo "make setup           Install the locked native development environment"
	@echo "make build           Build IMAGE for PLATFORM (Docker default if unset)"
	@echo "                     Set TARGET=dev for the development image"
	@echo "                     Set TARGET=research for the standalone research image"
	@echo "make format          Apply Ruff formatting"
	@echo "make lint            Run Ruff lint checks"
	@echo "make typecheck       Run Pyright"
	@echo "make test            Run checkout tests (PYTEST_ARGS= includes archived tests)"
	@echo "make verify          Check the lock, lint, formatting, typing and tests"
	@echo "make smoke           Run the native numerical fixture (STEPS=1000 by default)"
	@echo "make smoke-container Run the numerical fixture from IMAGE"
	@echo "make smoke-research  Run the research image defaults and copy demo outputs"
	@echo "make package-check   Build distributions and test a locked standalone wheel install"
	@echo "make experiment-smoke Run the container fixture and persist results"
	@echo "make smoke-render     Run the container rendering fixture and persist MP4"
	@echo "make scenario-smoke   Generate a synthetic scenario bank in Docker"
	@echo "make characterization-smoke  Verify Monte Carlo aggregation with synthetic outcomes"
	@echo "make demo            Run the synthetic-evidence AdEPT demonstration"
	@echo "make characterize    Run approved local cells or rebuild archived characterization"
	@echo "make verify-characterization TRANSPORT=path DIGEST=sha256"
	@echo "make experiment TREATMENT=name [TRANSPORT=path] [OUT=path]"
	@echo "make experiments    List frozen treatments (RESEARCH_ARGS=--execute runs them)"
	@echo "make analyze         Aggregate --run paths or use ARCHIVE_ROOT"
	@echo "make figures SOURCES=path     Render the original numerical evidence"
	@echo "make reproduce SOURCES=path [ARCHIVE_ROOT=path]"
	@echo "make clean-results RUN=name [RESEARCH_ROOT=path]"
	@echo "Research overrides: OUT, RESEARCH_ROOT, WORKERS, RESEARCH_ARGS. See docs/research-orchestration.md."
	@echo "make clean           Remove local Python tool caches"
	@echo "Aliases: sync=setup, check=verify, run=smoke, smoke-local=smoke, docker-run=smoke-container"

setup:
	uv sync --locked

sync: setup
run smoke-local: smoke
docker-run: smoke-container

smoke:
	MUJOCO_GL=disable $(UV_RUN) python -m adaptive_grasping --model "$(MODEL)" --steps "$(STEPS)"

smoke-container:
	docker run --rm --pull never --network none $(DOCKER_PLATFORM) "$(IMAGE)" \
		python -m adaptive_grasping --model "$(MODEL)" --steps "$(STEPS)"

smoke-research:
	bash .github/scripts/check-research-image.sh "$(IMAGE)" "$(PLATFORM)" "$(RESULTS)/research-image"

package-check:
	bash .github/scripts/check-package.sh

experiment-smoke: EXPERIMENT_CONFIG := smoke.json
experiment-smoke: GL := disable
smoke-render: EXPERIMENT_CONFIG := render-smoke.json
smoke-render: GL := osmesa
scenario-smoke: EXPERIMENT_CONFIG := scenario-smoke.json
scenario-smoke: GL := disable
characterization-smoke: EXPERIMENT_CONFIG := characterization-smoke.json
characterization-smoke: GL := disable
experiment-smoke smoke-render scenario-smoke characterization-smoke:
	@mkdir -p "$(RESULTS)"
	@revision=$$(git rev-parse HEAD) && status=$$(git status --porcelain) && \
		image_id=$$(docker image inspect "$(IMAGE)" --format '{{.Id}}') && \
		dirty=false && if [ -n "$$status" ]; then dirty=true; fi && \
	docker run --rm --init --network none $(DOCKER_PLATFORM) \
			--user "$$(id -u):$$(id -g)" \
			-e EK505_GIT_REVISION="$$revision" -e EK505_GIT_DIRTY="$$dirty" \
			-e EK505_IMAGE_ID="$$image_id" -e MUJOCO_GL="$(GL)" \
			--mount 'type=bind,source=$(CONFIGS),target=/app/configs,readonly' \
			--mount 'type=bind,source=$(RESULTS),target=/app/results' \
			"$$image_id" python -m adaptive_grasping \
			--config "/app/configs/$(EXPERIMENT_CONFIG)" --output /app/results

test:
	MUJOCO_GL=disable MPLBACKEND=Agg $(UV_RUN) python -m pytest $(PYTEST_ARGS)

lint:
	$(UV_RUN) ruff check .

format:
	$(UV_RUN) ruff format .

format-check:
	$(UV_RUN) ruff format --check .

typecheck:
	$(UV_RUN) pyright

lock-check:
	uv lock --check

verify: lock-check lint format-check typecheck test

check: verify

build:
	docker build $(DOCKER_PLATFORM) --target "$(TARGET)" -t "$(IMAGE)" .

demo:
	$(RESEARCH) demo --output "$(OUT)" $(RESEARCH_ARGS)

characterize:
	$(RESEARCH) characterize --output "$(OUT)" --workers "$(WORKERS)" $(RESEARCH_ARGS)

verify-characterization:
	$(RESEARCH) verify-characterization "$(TRANSPORT)" --digest "$(DIGEST)" $(RESEARCH_ARGS)

experiment:
	$(RESEARCH) experiment "$(TREATMENT)" --output "$(OUT)" $(TRANSPORT_FLAG) $(RESEARCH_ARGS)

experiments:
	$(RESEARCH) experiments --output "$(OUT)" --workers "$(WORKERS)" $(TRANSPORT_FLAG) $(RESEARCH_ARGS)

analyze:
	$(RESEARCH) analyze --output "$(OUT)" $(ARCHIVE_FLAG) $(RESEARCH_ARGS)

figures:
	$(RESEARCH) figures --output "$(OUT)" --sources "$(SOURCES)" $(RESEARCH_ARGS)

reproduce:
	$(RESEARCH) reproduce --output "$(OUT)" --sources "$(SOURCES)" $(ARCHIVE_FLAG) $(RESEARCH_ARGS)

clean-results:
	$(RESEARCH) clean-results --root "$(RESEARCH_ROOT)" "$(RUN)"

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
