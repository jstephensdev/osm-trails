import json
import tomllib
from http.client import HTTPConnection
from pathlib import Path

import pytest
from api_client import ask, example_body, running

import api.server
from api.service import build
from osm_trails import overpass_query


@pytest.fixture
def port():
    with running() as port:
        yield port


def test_health_returns_the_version(port):
    project = Path(__file__).parents[1] / "pyproject.toml"
    version = tomllib.loads(project.read_text())["project"]["version"]

    assert ask(port, "GET", "/health") == (
        200,
        {"status": "ok", "version": version},
    )


def test_query(port):
    assert ask(port, "POST", "/query", {"relation": 123}) == (
        200,
        {"query": overpass_query(123)},
    )


def test_build(port):
    body = example_body()

    assert ask(port, "POST", "/build", body) == (
        200,
        json.loads(json.dumps(build(body))),
    )


@pytest.mark.parametrize("path", ["/query", "/build"])
@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"<html>", "the body isn't valid JSON"),
        ({"relation": 0}, "relation must be a positive whole number"),
    ],
)
def test_bad_input_is_a_400(port, path, body, message):
    assert ask(port, "POST", path, body) == (
        400,
        {"code": "BAD_REQUEST", "message": message},
    )


def test_an_unknown_branch_is_a_400(port):
    body = example_body() | {"other_ways": ["2-9"]}

    assert ask(port, "POST", "/build", body) == (
        400,
        {"code": "BAD_REQUEST", "message": "no branch with ID 2-9"},
    )


def unfinished(body):
    body["response"]["remark"] = "runtime error"


def another_relation(body):
    body["relation"] = 999


def only_a_loop(body):
    body["response"]["elements"] = [
        {
            "type": "relation",
            "id": 1,
            "members": [{"type": "way", "ref": 1, "role": ""}],
        },
        {"type": "way", "id": 1, "nodes": [1, 2, 3, 1]},
        {"type": "node", "id": 1, "lon": 20.0, "lat": 10.0},
        {"type": "node", "id": 2, "lon": 20.0, "lat": 10.01},
        {"type": "node", "id": 3, "lon": 20.01, "lat": 10.0},
    ]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (unfinished, "TRAIL_INCOMPLETE_DATA"),
        (another_relation, "TRAIL_RELATION_MISSING"),
        (only_a_loop, "TRAIL_NO_LINE"),
    ],
)
def test_a_trail_that_cannot_be_built_is_a_422(port, change, code):
    body = example_body()
    change(body)

    status, answer = ask(port, "POST", "/build", body)

    assert (status, answer["code"]) == (422, code)
    assert answer["message"]


def test_an_unknown_path_is_a_404(port):
    status, answer = ask(port, "GET", "/match")

    assert (status, answer["code"]) == (404, "NOT_FOUND")


@pytest.mark.parametrize(
    ("method", "path", "allowed"),
    [
        ("POST", "/health", "GET"),
        ("GET", "/build", "POST"),
        ("PUT", "/query", "POST"),
        ("BREW", "/query", "POST"),
    ],
)
def test_the_wrong_method_is_a_405(port, method, path, allowed):
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    connection.request(method, path)
    answer = connection.getresponse()

    assert answer.status == 405
    assert answer.getheader("Allow") == allowed
    assert json.loads(answer.read())["code"] == "METHOD_NOT_ALLOWED"
    connection.close()


def test_an_unexpected_failure_hides_its_details(port, monkeypatch, capsys):
    def fail(body):
        raise RuntimeError("inside detail")

    monkeypatch.setattr(api.server, "build", fail)

    status, answer = ask(port, "POST", "/build", example_body())

    assert (status, answer["code"]) == (500, "INTERNAL_ERROR")
    assert "inside detail" not in answer["message"]
    assert "RuntimeError" in capsys.readouterr().err
    assert ask(port, "GET", "/health")[0] == 200
