.PHONY: help sync run docker-run smoke-local smoke-container smoke-render \
        experiment-smoke scenario-smoke characterization-smoke test lint format format-check typecheck check build clean

UV_RUN := uv run --locked
MODEL := models/common/world.xml
STEPS ?= 1000
IMAGE ?= ek505-fruit-grasping
PLATFORM ?= linux/arm64
CONFIGS ?= $(CURDIR)/configs
RESULTS ?= $(CURDIR)/results

help:
	@echo "make sync, format, lint, typecheck, test, check, build, clean"
	@echo "make smoke-local      Run the local numerical simulation fixture"
	@echo "make smoke-container  Run the container numerical simulation fixture"
	@echo "make experiment-smoke Run the container fixture and persist results"
	@echo "make smoke-render     Run the container rendering fixture and persist MP4"
	@echo "make scenario-smoke   Generate a synthetic scenario bank in Docker"
	@echo "make characterization-smoke  Verify Monte Carlo aggregation with synthetic outcomes"

sync:
	uv sync --locked

run: smoke-local
docker-run: smoke-container

smoke-local:
	$(UV_RUN) python -m adaptive_grasping --model "$(MODEL)" --steps "$(STEPS)"

smoke-container:
	docker run --rm --network none --platform "$(PLATFORM)" "$(IMAGE)" \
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
		docker run --rm --init --network none --platform "$(PLATFORM)" \
			--user "$$(id -u):$$(id -g)" \
			-e EK505_GIT_REVISION="$$revision" -e EK505_GIT_DIRTY="$$dirty" \
			-e EK505_IMAGE_ID="$$image_id" -e MUJOCO_GL="$(GL)" \
			--mount 'type=bind,source=$(CONFIGS),target=/app/configs,readonly' \
			--mount 'type=bind,source=$(RESULTS),target=/app/results' \
			"$$image_id" python -m adaptive_grasping \
			--config "/app/configs/$(EXPERIMENT_CONFIG)" --output /app/results

test:
	$(UV_RUN) pytest tests/

lint:
	$(UV_RUN) ruff check .

format:
	$(UV_RUN) ruff format .

format-check:
	$(UV_RUN) ruff format --check .

typecheck:
	$(UV_RUN) pyright

check: lint format-check typecheck test

build:
	docker build --platform "$(PLATFORM)" -t "$(IMAGE)" .

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
