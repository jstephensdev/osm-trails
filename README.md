# osm-trails

> **Status:** in early development.

Turn an OpenStreetMap hiking route into one continuous line.

In OpenStreetMap, a long trail is a relation: a list of separate ways that can be out of order, reversed, repeated, split into alternates or missing pieces. `osm-trails` joins them into a single line, from south to north unless you [choose another direction](#choose-the-direction), and reports what it had to decide along the way:

- **Gaps** where the mapped trail is broken
- **Branches** where the trail has two ways, so you can choose the longer one
- **Left-out pieces** such as dead ends and loose segments
- **Suggested splits** at trailheads and parking the trail can be reached from

It has no dependencies outside the Python standard library, includes type information, and makes no network requests of its own.

## Install

Requires Python 3.12 or later.

```sh
pip install git+https://github.com/jstephensdev/osm-trails@v0.4.0
```

## Quick start

Find the route's relation ID in its OpenStreetMap address: `openstreetmap.org/relation/<ID>`. Then, from the command line:

```sh
osm-trails query <ID> > query.txt
curl --fail --user-agent osm-trails --data-urlencode data@query.txt --output download.json https://overpass-api.de/api/interpreter &&
  mv download.json response.json &&
  osm-trails build <ID> response.json > trail.geojson
```

The GeoJSON opens in any map tool that reads the format. A long trail can take the public Overpass server a few minutes, so keep the response and reuse it. If a download fails, nothing is built and a `response.json` you already have stays as it was. `--user-agent` names the client, because the server refuses `curl`'s default name.

To try it without downloading anything, build the made-up trail in this repository:

```sh
osm-trails build 1 examples/response.json > trail.geojson
```

```text
2.8 km, gaps: 1, branches: 1, left out: 1, suggested splits: 2
```

## Use it from Python

```python
import json

from osm_trails import build_trail

with open("examples/response.json") as file:
    data = json.load(file)

trail = build_trail(data, relation=1)

print(f"{trail.length_meters:.0f} m")

for gap in trail.line.gaps:
    print(f"Gap of {gap.meters:.0f} m")

for split in trail.splits:
    print(f"{split.name}: {split.split_meters:.0f} m along the trail")

geojson = trail.to_geojson()
```

```text
2780 m
Gap of 56 m
South Gate: 0 m along the trail
Example Lot: 2224 m along the trail
```

### Choose the other way at a branch

The line takes the shorter way at each branch. Pass a branch's ID to take the longer one:

```python
branch = trail.line.branches[0]
longer = build_trail(data, relation=1, other_ways=[branch.id])
```

On the command line, use `--other-way <branch ID>`. Branch IDs are in the GeoJSON. An ID that matches no branch is refused with a `ValueError` that names it. A saved ID can stop matching after the map changes.

### Choose the direction

The line runs from south to north unless you choose `north_to_south`, `east_to_west` or `west_to_east`:

```python
southbound = build_trail(data, relation=1, direction="north_to_south")

for split in southbound.splits:
    print(f"{split.name}: {split.split_meters:.0f} m along the trail")
```

```text
Example Lot: 556 m along the trail
South Gate: 2780 m along the trail
```

On the command line, use `--direction north_to_south`. The two ends of the line decide where it starts, so pick the axis the trail mostly follows.

### Find a place again after the map changes

Trails get rerouted and remapped. `LineMatcher` finds a saved point on a newer line:

```python
from osm_trails import LineMatcher

newer = build_trail(newer_data, relation=1)
matcher = LineMatcher(newer.coordinates)
found = matcher.point((20.0, 10.02), near_meters=2224)
if found:
    print(found.coordinate, found.meters)
```

`matcher.stretch(...)` does the same for a section. Both return `None` rather than guess when nothing on the new line is within 25 m, and `stretch` also does when a section could be in more than one place.

### Errors

`build_trail` raises `TrailDataError`, with a `code`, when it can't build a line it can stand behind:

| Code | Cause |
| --- | --- |
| `TRAIL_INCOMPLETE_DATA` | Overpass reported a problem, or part of the route is missing or invalid |
| `TRAIL_RELATION_MISSING` | The response doesn't hold the relation |
| `TRAIL_NO_LINE` | No part of the route has two ends |

## Use it over HTTP

A web app can use osm-trails without installing Python. Build the image and start it, from the repository root:

```sh
docker build -f api/Dockerfile -t osm-trails-api .
docker run --rm --name osm-trails-api --memory 1g -p 127.0.0.1:8000:8000 osm-trails-api
```

Then ask whether it is ready:

```sh
curl http://127.0.0.1:8000/health
```

`POST /query` returns the Overpass query and `POST /build` builds a trail from the response. [HTTP API](docs/api.md) has the exact formats, errors and limits. Press Ctrl-C to stop it. It has no sign-in, so keep it on a private network.

## How it works

1. The ways become a graph, joined where they share a node.
2. In each connected piece, the line is the shortest route between the two dead ends farthest apart.
3. Pieces that continue each other are joined, and each space between them is reported as a gap.
4. Second routes between two points of the line become branches. Everything else is listed as left out.
5. Trailheads and parking become suggested splits if they are beside the line or a mapped footpath leads to it.

[Behavior and interface](docs/behavior.md) has the exact rules and distances.

## Limits

- Some connected part of a route needs two dead ends. A closed loop is refused, and so is a loop with a single path leading to it.
- Only the two ends of the line decide its direction, so a winding trail can head another way in between.
- East and west can be swapped on a trail that crosses the 180° meridian.
- Barriers, closures and one-way paths aren't considered.
- The distances, such as the 25 m match, are fixed.

## Planned

- **Support loop trails.** Today a route that is only a closed loop is refused. The plan is to build a line that starts and ends at the same place.
- **Adjust the distances.** Today they are fixed. The plan is to let you set them, such as how close a match must be and how far a trailhead or parking can be from the trail.
- **Find saved places over HTTP.** Today `LineMatcher` is only in the Python library. The plan is to add `POST /match` to the API.

## Project structure

```text
osm_trails/
  trail.py, __main__.py            one-call build, GeoJSON and the command
  query.py, snapshot.py            write the Overpass query, read the response
  graph.py, routes.py, branches.py, line.py, direction.py
                                   turn the ways into one line
  suggestions.py, footpaths.py     suggested splits at trailheads and parking
  matching.py                      find saved places on another line
  indexed.py, nearby.py            search for what is near a position
api/                               the HTTP API and its image, not in the package
docs/behavior.md                   exact rules and interface
docs/api.md                        HTTP requests, answers and errors
examples/                          a sample response
scripts/                           Docker checks, install test and image test
tests/                             tests, with made-up trails in trail_snapshots.py
```

## Development

Use either Docker or [uv](https://docs.astral.sh/uv/), from the repository root. There is nothing to start or stop: each Docker command removes its container when it finishes. Container names start with `osm-trails-` and end with a number, so commands can run at the same time. Named images and build cache stay.

| Purpose | Docker | uv |
| --- | --- | --- |
| Tests, lint, format check and types together | `sh scripts/check.sh` | |
| Tests | | `uv run --locked --python 3.12 pytest` |
| Lint | | `uv run --locked --python 3.12 ruff check .` |
| Format check | | `uv run --locked --python 3.12 ruff format --check .` |
| Types | | `uv run --locked --python 3.12 mypy` |
| One test | See below | `uv run --locked --python 3.12 pytest tests/test_trail.py::test_name` |
| Apply formatting | See below | `uv run --locked --python 3.12 ruff format .` |
| Update `uv.lock` | See below | `uv lock` |
| Package install | `sh scripts/test-install.sh` | |
| API image | `sh scripts/test-image.sh` | |

`scripts/check.sh` stops at the first failure. It and the Docker commands below for one test and formatting use `scripts/run.sh`, which rebuilds the image each time, so they always use the current code. Rebuilding also removes the unnamed images it leaves behind, for this project only. `scripts/test-install.sh` installs the package in a clean container and runs its command. That container gets only the files the package needs.

`scripts/test-image.sh` builds the API image, starts it with 1 GB of memory, waits until it is healthy and builds the example trail. It needs `curl`. Run it when you change `api/`. To test the image for another kind of processor, set `PLATFORM`, as in `PLATFORM=linux/amd64 sh scripts/test-image.sh`.

The scripts use Python 3.12, the oldest supported version. To use another, set `PYTHON_VERSION`, as in `PYTHON_VERSION=3.14 sh scripts/check.sh`. The uv commands download Python 3.12 if you don't have it. `--locked` stops with an error if `uv.lock` is out of date.

To run one test with Docker, replace the file and test name:

```sh
sh scripts/run.sh test python -B -m pytest -q -p no:cacheprovider tests/test_trail.py::test_name
```

To apply formatting with Docker, which rewrites Python files in your checkout and Python examples in its Markdown files:

```sh
sh scripts/run.sh format --write ruff format --no-cache .
```

To add or upgrade a development package, edit its version in `pyproject.toml`, update `uv.lock`, then run the checks. With Docker, update `uv.lock` using the uv version that the `Dockerfile` names:

```sh
docker run --rm --name "osm-trails-lock-$$" -v "$PWD:/app" -w /app ghcr.io/astral-sh/uv:0.9.30-python3.12-bookworm-slim uv lock
```

## License

The code is under the [MIT License](LICENSE). Data from OpenStreetMap is © OpenStreetMap contributors and available under the [Open Database License](https://www.openstreetmap.org/copyright). Credit them when you publish a trail built from it.
