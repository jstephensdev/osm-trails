"""Refused bodies, one build at a time, and health during a build."""

import json
import socket
import threading

import pytest
from api_client import ask, example_body, running

import api.server

MIB = 1024 * 1024


@pytest.fixture
def port():
    with running() as port:
        yield port


def open_request(port, path, *headers):
    """Send a request's headers alone, keeping the connection open."""
    connection = socket.create_connection(("127.0.0.1", port), timeout=20)
    lines = [f"POST {path} HTTP/1.1", "Host: localhost", *headers, "", ""]
    connection.sendall("\r\n".join(lines).encode())
    return connection


def read_answer(connection):
    """Read until the server closes the connection."""
    with connection, connection.makefile("rb") as file:
        head, _, body = file.read().partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)["code"]


@pytest.mark.parametrize(
    ("path", "limit"), [("/build", 51 * MIB), ("/query", 64 * 1024)]
)
def test_a_body_over_the_limit_is_refused_before_it_is_sent(port, path, limit):
    connection = open_request(port, path, f"Content-Length: {limit + 1}")

    assert read_answer(connection) == (413, "BODY_TOO_LARGE")


@pytest.mark.parametrize(
    ("path", "limit"), [("/build", 51 * MIB), ("/query", 64 * 1024)]
)
def test_a_body_at_the_limit_is_accepted(port, path, limit):
    with open_request(
        port, path, f"Content-Length: {limit}", "Expect: 100-continue"
    ) as connection:
        assert connection.recv(100).startswith(b"HTTP/1.1 100 ")


def test_a_client_that_sends_a_large_body_anyway_gets_the_answer(port):
    status, answer = ask(port, "POST", "/build", b" " * (51 * MIB + 1))

    assert (status, answer["code"]) == (413, "BODY_TOO_LARGE")


def test_a_body_over_the_limit_is_never_asked_for(port):
    connection = open_request(
        port, "/build", "Content-Length: 99999999", "Expect: 100-continue"
    )

    assert read_answer(connection) == (413, "BODY_TOO_LARGE")


@pytest.mark.parametrize("header", ["X: 1", "Transfer-Encoding: chunked"])
def test_a_body_of_unknown_length_is_a_411(port, header):
    connection = open_request(port, "/build", header)

    assert read_answer(connection) == (411, "LENGTH_REQUIRED")


@pytest.mark.parametrize("length", ["-1", "ten", "+5", ""])
def test_an_invalid_length_is_a_400(port, length):
    connection = open_request(port, "/build", f"Content-Length: {length}")

    assert read_answer(connection) == (400, "BAD_REQUEST")


def test_a_body_cut_short_is_a_400(port):
    connection = open_request(port, "/build", "Content-Length: 10")
    connection.sendall(b"{}")
    connection.shutdown(socket.SHUT_WR)

    assert read_answer(connection) == (400, "BAD_REQUEST")


def test_a_stalled_body_is_a_408_and_the_next_build_runs(port, monkeypatch):
    monkeypatch.setattr(api.server, "UPLOAD_SECONDS", 0.2)
    connection = open_request(port, "/build", "Content-Length: 10")

    assert read_answer(connection) == (408, "BODY_TIMEOUT")
    assert ask(port, "POST", "/build", example_body())[0] == 200


@pytest.fixture
def held(monkeypatch):
    """Make each build wait. Return events for its start and its release."""
    started, release = threading.Event(), threading.Event()

    def wait(body):
        started.set()
        assert release.wait(20)
        return {}

    monkeypatch.setattr(api.server, "build", wait)
    yield started, release
    release.set()


def test_other_requests_are_answered_during_a_build(port, held):
    started, release = held
    first = open_request(port, "/build", "Content-Length: 2")
    first.sendall(b"{}")
    assert started.wait(20)

    connection = socket.create_connection(("127.0.0.1", port), timeout=5)
    connection.sendall(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
    with connection:
        assert connection.recv(100).startswith(b"HTTP/1.1 200 ")
    assert ask(port, "POST", "/query", {"relation": 1})[0] == 200

    release.set()
    with first:
        assert first.recv(100).startswith(b"HTTP/1.1 200 ")


def test_a_second_build_waits_without_its_body_being_asked_for(port, held):
    started, release = held
    first = open_request(port, "/build", "Content-Length: 2")
    first.sendall(b"{}")
    assert started.wait(20)

    second = open_request(
        port, "/build", "Content-Length: 2", "Expect: 100-continue"
    )
    second.settimeout(0.5)
    with pytest.raises(TimeoutError):
        second.recv(100)

    release.set()
    second.settimeout(20)
    with first, second:
        assert second.recv(100).startswith(b"HTTP/1.1 100 ")
        second.sendall(b"{}")
        assert second.recv(100).startswith(b"HTTP/1.1 200 ")


@pytest.mark.parametrize("path", ["/query", "/build"])
def test_a_request_from_a_web_page_is_refused_unread(port, path):
    # Browsers add Origin to a POST that a page sends.
    connection = open_request(
        port,
        path,
        "Origin: https://example.com",
        "Content-Length: 2",
        "Expect: 100-continue",
    )

    assert read_answer(connection) == (403, "FORBIDDEN_ORIGIN")
