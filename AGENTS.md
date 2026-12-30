# Working on osm-trails

- **Docker:** run development tools only in Docker. Read [Docker commands](CONTRIBUTING.md#docker-commands) before running anything. Use only those commands, plus ones that only read. If a task needs something else, ask first.
- **Behavior:** work from [Behavior and interface](docs/behavior.md) and the [HTTP API](docs/api.md), and update them in the same change. If something is missing or unclear, ask.
- **Public interfaces:** ask before changing anything exported from `osm_trails`, the command's options, the GeoJSON output, the HTTP API or an existing default.
- **Library limits:** no third-party runtime dependencies, network requests, storage or rules specific to one application.
- **Tests come first:** see [Test-driven development](CONTRIBUTING.md#test-driven-development). All checks pass before a push, unless only docs changed.
- **Decisions:** read [DESIGN.md](DESIGN.md) before changing how something is built. If a request conflicts with it, say so.
- **Ask before adding** a dependency or a document.
- **Private data:** use made-up trails only. Never commit or share credentials, personal data, GPS recordings, or map data saved from real trails, and don't overwrite or delete saved map data.
- **Git:** work on a branch from an up-to-date local `main`. Commit, push, open a pull request or merge only when asked.
- **No GitHub Actions:** checks run locally by choice, so don't add or suggest hosted checks.
