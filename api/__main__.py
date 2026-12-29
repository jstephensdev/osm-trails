"""Run the API with ``python -m api``."""

import signal
import sys

from .server import create_server

PORT = 8000


def main() -> None:
    """Serve until Docker or Ctrl-C stops it."""
    # As a container's first process, Python ignores SIGTERM by default.
    for stop in (signal.SIGTERM, signal.SIGINT):
        signal.signal(stop, lambda *_: sys.exit(0))
    with create_server("0.0.0.0", PORT) as server:
        print(f"Listening on port {PORT}", file=sys.stderr)
        server.serve_forever()


if __name__ == "__main__":
    main()
