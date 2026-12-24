#!/bin/sh
# Update uv.lock after editing pyproject.toml. Needs network access.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^ARG UV_VERSION=//p' Dockerfile)
docker run --rm -v "$PWD:/app" -w /app "ghcr.io/astral-sh/uv:$version-python3.12-bookworm-slim" uv lock "$@"
