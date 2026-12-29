#!/bin/sh
# Install the package in a clean container and run its command.
# Needs network access to download the build tools.
set -eu
cd "$(dirname "$0")/.."
# Share only what the package needs, because the build tools are downloaded.
set --
for path in pyproject.toml README.md LICENSE osm_trails examples; do
  set -- "$@" --mount \
    "type=bind,source=$PWD/$path,target=/checkout/$path,readonly"
done
# --init and the TINI setting pass Ctrl-C to everything in the container.
docker run --rm --init -e TINI_KILL_PROCESS_GROUP=1 \
  --name "osm-trails-install-$$" "$@" \
  "python:${PYTHON_VERSION:-3.12}-slim" sh -euc '
cp -R /checkout /tmp/source
pip install -q --root-user-action=ignore --disable-pip-version-check /tmp/source
cd /
python -c "from importlib.resources import files; assert files(\"osm_trails\").joinpath(\"py.typed\").is_file()"
osm-trails build 1 /checkout/examples/response.json > /tmp/trail.geojson
python -m json.tool /tmp/trail.geojson > /dev/null
pip show osm-trails > /dev/null
echo "Installed and ran osm-trails."
'
