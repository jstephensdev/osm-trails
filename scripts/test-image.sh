#!/bin/sh
# Build the API image, start it as a user would, and build the example trail.
# Needs curl, and network access if Docker doesn't have the Python image yet.
#   PLATFORM=linux/amd64 sh scripts/test-image.sh    to test another processor
set -eu
cd "$(dirname "$0")/.."
platform=${PLATFORM:-}
suffix=$(printf %s "$platform" | tr / -)
image=osm-trails-api:test${suffix:+-$suffix}
name=osm-trails-api-test${suffix:+-$suffix}-$$

# The label lets scripts/build.sh remove the images this one replaces.
docker build -q ${platform:+--platform "$platform"} --label osm-trails=true \
  -f api/Dockerfile -t "$image" . > /dev/null

trap 'docker rm -f "$name" > /dev/null 2>&1 || true' EXIT
trap 'exit 130' INT TERM
docker run -d ${platform:+--platform "$platform"} --pull never --name "$name" \
  --memory 1g --memory-swap 1g --read-only --cap-drop ALL \
  -p 127.0.0.1::8000 "$image" > /dev/null

health=starting
for _ in $(seq 60); do
  health=$(docker inspect -f '{{.State.Health.Status}}' "$name")
  [ "$health" = starting ] || break
  sleep 1
done
if [ "$health" != healthy ]; then
  echo "The container is $health." >&2
  docker logs "$name" >&2
  exit 1
fi

if [ "$(docker exec "$name" id -u)" = 0 ]; then
  echo "The container runs as root." >&2
  exit 1
fi

address=$(docker port "$name" 8000)
curl --fail --silent --show-error --max-time 20 "http://$address/health"
echo
{
  printf '{"relation": 1, "response": '
  cat examples/response.json
  printf '}'
} | curl --fail --silent --show-error --max-time 60 --data-binary @- \
  "http://$address/build" |
  docker exec -i "$name" python -c '
import json, sys
trail = json.load(sys.stdin)
assert trail["name"] == "Example Trail", trail["name"]
counts = {key: len(trail[key]) for key in ("gaps", "branches", "left_out", "splits")}
assert counts == {"gaps": 1, "branches": 1, "left_out": 1, "splits": 2}, counts
assert trail["coordinates"][0] == [20.0, 10.0], trail["coordinates"][0]
'

docker stop "$name" > /dev/null
code=$(docker inspect -f '{{.State.ExitCode}}' "$name")
if [ "$code" != 0 ]; then
  echo "The container stopped with status $code." >&2
  exit 1
fi
arch=$(docker image inspect -f '{{.Os}}/{{.Architecture}}' "$image")
echo "Started the $arch image and built the example trail."
