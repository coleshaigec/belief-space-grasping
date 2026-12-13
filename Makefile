.PHONY: help setup sync run docker-run smoke smoke-local smoke-container smoke-render \
        experiment-smoke scenario-smoke characterization-smoke test lint format format-check \
        typecheck lock-check verify check build clean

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

help:
	@echo "make setup           Install the locked native development environment"
	@echo "make build           Build IMAGE for PLATFORM (Docker default if unset)"
	@echo "                     Set TARGET=dev for the development image"
	@echo "make format          Apply Ruff formatting"
	@echo "make lint            Run Ruff lint checks"
	@echo "make typecheck       Run Pyright"
	@echo "make test            Run checkout tests (PYTEST_ARGS= includes archived tests)"
	@echo "make verify          Check the lock, lint, formatting, typing and tests"
	@echo "make smoke           Run the native numerical fixture (STEPS=1000 by default)"
	@echo "make smoke-container Run the numerical fixture from IMAGE"
	@echo "make experiment-smoke Run the container fixture and persist results"
	@echo "make smoke-render     Run the container rendering fixture and persist MP4"
	@echo "make scenario-smoke   Generate a synthetic scenario bank in Docker"
	@echo "make characterization-smoke  Verify Monte Carlo aggregation with synthetic outcomes"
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

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
