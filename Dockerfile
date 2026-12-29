ARG UV_VERSION=0.9.30
ARG PYTHON_VERSION=3.12
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

FROM python:${PYTHON_VERSION}-slim
WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON=/usr/local/bin/python \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1 \
    PATH=/opt/venv/bin:$PATH
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-install-project
COPY osm_trails/ ./osm_trails/
COPY api/ ./api/
COPY examples/ ./examples/
COPY tests/ ./tests/
# scripts/build.sh uses this label to find the images it replaced.
LABEL osm-trails=true
CMD ["python", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
