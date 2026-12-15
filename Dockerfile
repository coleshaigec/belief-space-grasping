FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MUJOCO_GL=disable \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1

WORKDIR /app

# Use a dated Debian package index for repeatable native dependency resolution.
ARG DEBIAN_SNAPSHOT=20261205T000000Z
RUN rm /etc/apt/sources.list.d/debian.sources && \
    printf '%s\n' \
      "deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/${DEBIAN_SNAPSHOT}/ bookworm main" \
      "deb [check-valid-until=no] https://snapshot.debian.org/archive/debian-security/${DEBIAN_SNAPSHOT}/ bookworm-security main" \
      > /etc/apt/sources.list && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install -y --no-install-recommends libglfw3 libosmesa6 ffmpeg && \
    rm -rf /var/lib/apt/lists/*

FROM base AS build-env
COPY --from=ghcr.io/astral-sh/uv:0.9.0@sha256:8f926a80debadba6f18442030df316c0e2b28d6af62d1292fb44b1c874173dc0 /uv /bin/
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./

FROM build-env AS package
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups --no-install-project
COPY src/adaptive_grasping ./src/adaptive_grasping
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-default-groups --no-editable

FROM scratch AS research-source
COPY src/adaptive_grasping /app/src/adaptive_grasping
COPY models /app/models
COPY configs /app/configs
COPY analysis /app/analysis
COPY experiments /app/experiments
COPY scc /app/scc
COPY main_results.py Dockerfile Makefile /app/

FROM build-env AS dev
RUN apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install -y --no-install-recommends make nodejs && \
    rm -rf /var/lib/apt/lists/*
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-install-project
COPY --from=research-source /app /app
COPY tests ./tests
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked
# The dev image already has the locked environment. Run checks offline without resyncing it.
ENV UV_NO_SYNC=1

FROM build-env AS research-env
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY --from=research-source /app /app
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable

FROM base AS research
ARG IMAGE_SOURCE
ARG IMAGE_REVISION
ARG IMAGE_VERSION
LABEL org.opencontainers.image.title="AdEPT research" \
      org.opencontainers.image.description="Bayesian estimation and economic stopping for adaptive robotic grasping" \
      org.opencontainers.image.source="${IMAGE_SOURCE}" \
      org.opencontainers.image.revision="${IMAGE_REVISION}" \
      org.opencontainers.image.version="${IMAGE_VERSION}"
COPY --from=research-env /app /app
RUN install -d -o 65532 -g 65532 /app/results
ENV PATH="/app/.venv/bin:$PATH" MPLCONFIGDIR=/tmp/adept-matplotlib \
    EK505_GIT_REVISION="${IMAGE_REVISION}"
USER 65532:65532
ENTRYPOINT ["python", "-m", "experiments.research"]
CMD ["demo", "--output", "/app/results/demo"]

FROM base AS runtime
COPY --from=package /app/.venv /app/.venv
COPY src/adaptive_grasping/assets/world.xml ./models/common/world.xml
COPY models/common/render_smoke.xml ./models/common/render_smoke.xml
COPY configs ./configs
RUN install -d -o 65532 -g 65532 /app/results
ENV PATH="/app/.venv/bin:$PATH"
USER 65532:65532
CMD ["adaptive-grasping"]
