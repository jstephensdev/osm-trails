# Working on osm-trails

You need Docker and a Unix-style shell. The API image test also needs `curl`. Python and the development tools run only in Docker.

A change is done when [Behavior and interface](docs/behavior.md) describes it, tests cover it and the checks pass.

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
examples/                          a sample response
scripts/                           Docker checks, install test and image test
tests/                             tests, with made-up trails in trail_snapshots.py
```

## Docker commands

Run these from the repository root. There is nothing to start or stop: each command removes its container when it finishes.

### While you work

To run one test, replace the file and test name:

```sh
sh scripts/run.sh test python -B -m pytest -q -p no:cacheprovider tests/test_trail.py::test_name
```

### When the change is ready

Run these in order. If one fails, fix the problem and start again from the top.

```sh
# 1. Format the Python files, and the Python examples in Markdown files
sh scripts/run.sh format --write ruff format --no-cache .

# 2. Tests, lint, format check and types
sh scripts/check.sh

# 3. Only if you changed packaging, pyproject.toml or the command
sh scripts/test-install.sh

# 4. Only if you changed api/
sh scripts/test-image.sh
```

### Changing a development package

Edit its version in `pyproject.toml`, update `uv.lock` with the uv version that the `Dockerfile` names, then run the checks:

```sh
docker run --rm --name "osm-trails-lock-$$" -v "$PWD:/app" -w /app ghcr.io/astral-sh/uv:0.9.30-python3.12-bookworm-slim uv lock
```

### Good to know

- **Always the current code:** `scripts/check.sh` and `scripts/run.sh` rebuild the image each time, and remove this project's unnamed images that the rebuild replaces. Named images and build cache stay.
- **Several at once:** container names end with a number, so commands can run at the same time.
- **Python version:** the scripts use 3.12, the oldest supported version. To use another, set `PYTHON_VERSION`, as in `PYTHON_VERSION=3.14 sh scripts/check.sh`.
- **Install test:** installs the package in a clean container, which gets only the files the package needs, and runs its command.
- **Image test:** starts the API image with 1 GB of memory, waits until it is healthy and builds the example trail. To test another kind of processor, set `PLATFORM`, as in `PLATFORM=linux/amd64 sh scripts/test-image.sh`.

## Testing

All the checks pass in Docker before anything is pushed, with no test skipped. Changes that only touch Markdown files can skip them, but run the format command if you change a Python example. There's no hosted CI.

Tests live in `tests/` and use made-up trails, such as those in `tests/trail_snapshots.py`.

### Test-driven development

For each new or changed behavior:

1. **Red:** write a test for it, run it, and watch it fail for the right reason.
2. **Green:** write the simplest code that makes it pass.
3. **Refactor:** tidy the code, keeping every test green.

- **Bugs** start with a failing test that reproduces them, where practical.
- **Never change a test just to make it pass.** Change it only when the specified behavior changes.

## Code quality

- Prefer the simplest solution that works, and reuse what is already here. Give each file one job.
- Fix lint and type findings rather than silencing them. When an ignore is unavoidable, limit it to that error code and put the reason beside it.
- Keep unrelated changes separate.

## Releasing

With the owner's approval, update `version` in `pyproject.toml` using [Semantic Versioning](https://semver.org/), [`uv.lock`](#changing-a-development-package), and the tag in the README's install command. After the merge, push a `vX.Y.Z` tag for the merged commit.
