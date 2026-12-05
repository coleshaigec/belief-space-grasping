FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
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

COPY --from=ghcr.io/astral-sh/uv:0.9.0@sha256:8f926a80debadba6f18442030df316c0e2b28d6af62d1292fb44b1c874173dc0 /uv /uvx /bin/
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

COPY src/adaptive_grasping ./src/adaptive_grasping
COPY models ./models
COPY configs ./configs
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable

ENV PATH="/app/.venv/bin:$PATH"
CMD ["python", "-m", "adaptive_grasping"]
