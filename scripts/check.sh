#!/bin/sh
# Run the tests, lint, formatting and type checks in Docker.
#   PYTHON_VERSION=3.14 sh scripts/check.sh    to use another Python version
set -eu
cd "$(dirname "$0")/.."
version=${PYTHON_VERSION:-3.12}
image=osm-trails:py$version
docker build -q --build-arg "PYTHON_VERSION=$version" -t "$image" .
docker run --rm --network none "$image"
docker run --rm --network none "$image" ruff check --no-cache .
docker run --rm --network none "$image" ruff format --no-cache --check .
docker run --rm --network none "$image" mypy --cache-dir=/dev/null
