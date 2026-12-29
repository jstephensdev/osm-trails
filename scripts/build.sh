#!/bin/sh
# Build the test image and print its ID, then remove the images of this
# project it replaced.
#   PYTHON_VERSION=3.14 sh scripts/build.sh    to use another Python version
set -eu
cd "$(dirname "$0")/.."
version=${PYTHON_VERSION:-3.12}
docker build -q --build-arg "PYTHON_VERSION=$version" -t "osm-trails:py$version" .
# The Dockerfile sets this label, so other projects' images are left alone.
docker image prune -f --filter label=osm-trails > /dev/null ||
  echo "Couldn't remove replaced images. The next build will try again." >&2
