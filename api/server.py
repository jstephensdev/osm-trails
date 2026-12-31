"""Serve the API over HTTP."""

import json
import re
import socket
import sys
import tomllib
import traceback
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from threading import Lock
from time import monotonic
from typing import Any

from osm_trails import TrailDataError

from .service import RequestError, build, parse, write_query

_PROJECT = Path(__file__).parents[1] / "pyproject.toml"
VERSION = tomllib.loads(_PROJECT.read_text("utf-8"))["project"]["version"]

# An Overpass response of 50 MiB, and room for the other fields.
BUILD_LIMIT = 51 * 1024 * 1024
QUERY_LIMIT = 64 * 1024
# A build waits for its body while others wait for the build.
UPLOAD_SECONDS = 60.0
DISCARD_SECONDS = 10.0
_PART = 64 * 1024

_METHODS = {"/health": "GET", "/query": "POST", "/build": "POST"}

_Answer = tuple[int, dict[str, Any]]


def _problem(status: int, code: str, message: str) -> _Answer:
    return status, {"code": code, "message": message}


class _Refusal(Exception):
    """A body that isn't read to its end."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.answer = _problem(status, code, message)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30
    server: "_Server"
    _asks_first = False
    _body_read = False

    def handle_expect_100(self) -> bool:
        """Ask for the body only when it is about to be read."""
        self._asks_first = True
        return True

    def do_GET(self) -> None:
        self._route()

    def do_POST(self) -> None:
        self._route()

    def send_error(
        self, code: int, message: str | None = None, explain: str | None = None
    ) -> None:
        """Answer in JSON when the base class refuses a request."""
        if code == 501:  # It has no do_ method for this one.
            self._route()
        else:
            text = message or "the request can't be read"
            self._send(_problem(code, "BAD_REQUEST", text))

    def _route(self) -> None:
        path = self.path.partition("?")[0]
        method = _METHODS.get(path)
        if method is None:
            self._send(_problem(404, "NOT_FOUND", "there is nothing here"))
        elif self.command != method:
            self._send(
                _problem(405, "METHOD_NOT_ALLOWED", f"use {method}"),
                {"Allow": method},
            )
        elif path == "/health":
            self._send((200, {"status": "ok", "version": VERSION}))
        elif "Origin" in self.headers:
            # A browser adds it to a POST from a web page, which could
            # otherwise use this computer to send one.
            text = "web pages can't call this API"
            self._send(_problem(403, "FORBIDDEN_ORIGIN", text))
        elif path == "/query":
            self._send(self._answer(write_query, QUERY_LIMIT))
        else:
            turn = self.server.build_lock
            self._send(self._answer(build, BUILD_LIMIT, turn))

    def _answer(
        self,
        answer: Callable[[Any], dict[str, Any]],
        limit: int,
        turn: AbstractContextManager[Any] | None = None,
    ) -> _Answer:
        """Read the body and answer it, or say what is wrong.

        The body is only read on this request's turn, so requests that
        wait don't hold theirs in memory.
        """
        try:
            length = self._length(limit)
            with turn or nullcontext():
                return 200, answer(parse(self._receive(length)))
        except _Refusal as refusal:
            return refusal.answer
        except RequestError as error:
            return _problem(400, "BAD_REQUEST", str(error))
        except TrailDataError as error:
            return _problem(422, error.code.value, str(error))
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return _problem(500, "INTERNAL_ERROR", "something went wrong")

    def _length(self, limit: int) -> int:
        """How long the body is, if it can be accepted."""
        length = self.headers.get("Content-Length")
        if length is None or "Transfer-Encoding" in self.headers:
            raise _Refusal(411, "LENGTH_REQUIRED", "send a Content-Length")
        if not re.fullmatch("[0-9]{1,18}", length):
            raise RequestError("the Content-Length isn't valid")
        if int(length) > limit:
            text = f"the body can be up to {limit} bytes"
            raise _Refusal(413, "BODY_TOO_LARGE", text)
        return int(length)

    def _receive(self, length: int) -> bytearray:
        if self._asks_first:
            self.send_response_only(100)
            self.end_headers()
        deadline = monotonic() + UPLOAD_SECONDS
        body = bytearray()
        try:
            while len(body) < length:
                self.connection.settimeout(max(deadline - monotonic(), 0.001))
                part = self.rfile.read1(min(_PART, length - len(body)))
                if not part:
                    raise RequestError("the body is shorter than it says")
                body += part
        except TimeoutError:
            text = f"the body took over {UPLOAD_SECONDS:g} seconds to arrive"
            raise _Refusal(408, "BODY_TIMEOUT", text) from None
        except ConnectionError:
            raise RequestError("the connection was lost") from None
        self.connection.settimeout(self.timeout)
        self._body_read = True
        return body

    def _discard_body(self) -> None:
        """Let a client that is still sending finish and read the answer.

        Closing with unread data would reset the connection.
        """
        deadline = monotonic() + DISCARD_SECONDS
        self.connection.shutdown(socket.SHUT_WR)
        while (left := deadline - monotonic()) > 0:
            self.connection.settimeout(left)
            if not self.connection.recv(_PART):
                break

    def _send(
        self, answer: _Answer, headers: dict[str, str] | None = None
    ) -> None:
        status, content = answer
        payload = json.dumps(content).encode()
        self.connection.settimeout(self.timeout)
        # A client that has gone away needs no answer.
        with suppress(ConnectionError, TimeoutError):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            # One request each, so an unread body is never taken for the next.
            self.send_header("Connection", "close")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
            if status >= 400 and not self._body_read:
                self._discard_body()


class _Server(ThreadingHTTPServer):
    def __init__(self, host: str, port: int):
        super().__init__((host, port), _Handler)
        self.build_lock = Lock()

    def server_bind(self) -> None:
        """Bind without the base class's search for the host's name.

        That search can send a DNS request.
        """
        TCPServer.server_bind(self)
        self.server_name = str(self.server_address[0])
        self.server_port = self.server_address[1]


def create_server(host: str, port: int) -> ThreadingHTTPServer:
    """A server that is ready to run. It builds one trail at a time."""
    return _Server(host, port)
