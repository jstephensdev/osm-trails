"""Run the API on this computer and send it requests."""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from typing import Any

from api.server import create_server

EXAMPLE = Path(__file__).parents[1] / "examples" / "response.json"


@contextmanager
def running() -> Iterator[int]:
    """Serve on a free port until the test ends."""
    with create_server("127.0.0.1", 0) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()
            thread.join()


def ask(
    port: int, method: str, path: str, body: Any = None
) -> tuple[int, Any]:
    """Send one request. Return the status and the parsed answer."""
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        connection.request(method, path, body)
        answer = connection.getresponse()
        assert answer.getheader("Content-Type") == "application/json"
        return answer.status, json.loads(answer.read())
    finally:
        connection.close()


def example_body() -> dict[str, Any]:
    return {"relation": 1, "response": json.loads(EXAMPLE.read_text())}
