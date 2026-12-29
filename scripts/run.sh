#!/bin/sh
# Build the test image, then run a command in a named, temporary container.
#   sh scripts/run.sh NAME COMMAND...            to work on a copy of the code
#   sh scripts/run.sh NAME --write COMMAND...    to change files in the checkout
set -eu
cd "$(dirname "$0")/.."
name=osm-trails-$1-$$
shift
write=
if [ "$1" = --write ]; then
  write=yes
  shift
fi
for attempt in 1 2 3; do
  image=$(sh scripts/build.sh)
  status=0
  # --init and the TINI setting pass Ctrl-C to everything in the container.
  docker run --rm --init -e TINI_KILL_PROCESS_GROUP=1 --pull never \
    --name "$name" --network none ${write:+-v "$PWD:/app"} "$image" "$@" || status=$?
  # Another build can remove the image before the container starts. Docker
  # exits with 125 when it can't start one.
  if [ "$status" -ne 125 ] ||
    docker image inspect "$image" > /dev/null 2>&1; then
    break
  fi
  echo "Another build replaced the image (attempt $attempt of 3)." >&2
done
exit "$status"
