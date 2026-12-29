# The image that runs the API. Build it from the repository root:
#   docker build -f api/Dockerfile -t osm-trails-api .
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim
LABEL org.opencontainers.image.source=https://github.com/jstephensdev/osm-trails \
      org.opencontainers.image.description="An HTTP API that turns an OpenStreetMap route relation into one continuous line" \
      org.opencontainers.image.licenses=MIT
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# The API reads its version from pyproject.toml.
COPY pyproject.toml ./
COPY osm_trails/ ./osm_trails/
COPY api/ ./api/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --start-interval=1s \
  CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=9)"]
CMD ["python", "-m", "api"]
