# Working on osm-trails

Guidance for anyone changing this repository, including coding agents.

osm-trails is a Python library and command that turns an OpenStreetMap route relation into one continuous line. The [README](README.md) covers usage, limits and planned work. [Behavior and interface](docs/behavior.md) is the specification.

## Run the checks

You need Docker or [uv](https://docs.astral.sh/uv/). Run commands from the repository root.

| Purpose | Docker | uv |
| --- | --- | --- |
| Tests, lint, format and types together | `sh scripts/check.sh` | |
| Tests | | `uv run --locked --python 3.12 pytest` |
| Lint | | `uv run --locked --python 3.12 ruff check .` |
| Format | | `uv run --locked --python 3.12 ruff format --check .` |
| Types | | `uv run --locked --python 3.12 mypy` |
| Package install | `sh scripts/test-install.sh` | |
| Update `uv.lock` after editing `pyproject.toml` | See below | `uv lock` |

To run one test with uv, use `uv run --locked --python 3.12 pytest tests/test_trail.py::test_name`. With Docker, build the image first, and rebuild it after each change:

```sh
docker build -t osm-trails:test .
docker run --rm --network none osm-trails:test python -B -m pytest -q -p no:cacheprovider tests/test_trail.py::test_name
```

To update `uv.lock` with Docker, use the `uv` version that the `Dockerfile` names:

```sh
docker run --rm -v "$PWD:/app" -w /app ghcr.io/astral-sh/uv:0.9.30-python3.12-bookworm-slim uv lock
```

- The uv commands use Python 3.12, the oldest supported version, as `scripts/check.sh` does by default. `--locked` makes them fail, rather than change `uv.lock`, when it is out of date.
- All the checks should pass before a change is merged, with no test skipped.
- Fix lint and type findings rather than silencing them. When an ignore is unavoidable, limit it to that error code and put the reason beside it.
- Run `scripts/test-install.sh` when you change packaging, `pyproject.toml` or the command.

## Make a change

- Write a test for new or changed behavior, and a regression test for a bug fix where practical. Don't change an existing test just to make it pass.
- Update `docs/behavior.md` and the README in the same change as the behavior they describe.
- Treat everything exported from `osm_trails`, the command's options and the GeoJSON output as public interfaces. Raise a change to them, or to an existing default, before building it.
- Keep the library free of third-party runtime dependencies, network requests, storage and rules specific to one application.
- Prefer the simplest solution that works, and reuse what is already here. Give each file one job.
- Keep unrelated changes separate.

## Data and privacy

- Use made-up trails in tests and examples, such as those in `tests/trail_snapshots.py`.
- Keep credentials, personal data, private file paths and GPS recordings out of files, commit messages and pull requests.
