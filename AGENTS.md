# Working on osm-trails

Guidance for anyone changing this repository, including coding agents.

osm-trails is a Python library and command that turns an OpenStreetMap route relation into one continuous line. The [README](README.md) covers usage, limits and planned work. [Behavior and interface](docs/behavior.md) is the specification.

## Run commands

- Read the [development commands](README.md#development) before using Docker or a development tool. For those, use only the commands listed there, plus ones that only read. If a task needs something else, ask first.
- Coding agents: use the Docker commands, not the uv ones. If Docker isn't available, ask first.
- Never print keys, passwords or the values in a `.env` file, including through `docker compose config`, `docker inspect` or `env` inside a container.
- All the checks should pass before a change is merged, with no test skipped.
- Fix lint and type findings rather than silencing them. When an ignore is unavoidable, limit it to that error code and put the reason beside it.
- Run `scripts/test-install.sh` when you change packaging, `pyproject.toml` or the command.

## Make a change

- Work on a branch. Commit or push only when asked.
- Write a test for new or changed behavior, and a regression test for a bug fix where practical. Don't change an existing test just to make it pass.
- Update `docs/behavior.md` and the README in the same change as the behavior they describe.
- Treat everything exported from `osm_trails`, the command's options and the GeoJSON output as public interfaces. Raise a change to them, or to an existing default, before building it.
- Keep the library free of third-party runtime dependencies, network requests, storage and rules specific to one application.
- Prefer the simplest solution that works, and reuse what is already here. Give each file one job.
- Keep unrelated changes separate.

## Data and privacy

- Use made-up trails in tests and examples, such as those in `tests/trail_snapshots.py`.
- Keep credentials, personal data, private file paths and GPS recordings out of files, commit messages and pull requests.
- Never commit or share files that Git ignores (`git status --ignored` lists them), `.env` files, or map responses and GeoJSON saved from real trails. Don't overwrite or delete them either, except files that tools recreate, such as `.venv` and caches.
