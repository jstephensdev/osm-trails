#!/bin/sh
# Run the tests, lint, formatting and type checks in Docker.
#   PYTHON_VERSION=3.14 sh scripts/check.sh    to use another Python version
set -eu
cd "$(dirname "$0")/.."
# One container, so every check uses the same image.
sh scripts/run.sh check sh -euc '
python -B -m pytest -q -p no:cacheprovider
ruff check --no-cache .
ruff format --no-cache --check .
mypy --cache-dir=/dev/null
'
