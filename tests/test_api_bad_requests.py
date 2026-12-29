import json
from pathlib import Path

import pytest

from api.service import RequestError, build, parse, write_query

EXAMPLE = Path(__file__).parents[1] / "examples" / "response.json"


@pytest.fixture
def body():
    return {"relation": 1, "response": json.loads(EXAMPLE.read_text())}


def test_parse_reads_json():
    assert parse('{"name": "Sentier é"}'.encode()) == {"name": "Sentier é"}


@pytest.mark.parametrize(
    "raw",
    [b"", b"<html>", b'{"relation": 1', b"\xff\xfe\xfa", b"[" * 200_000],
    ids=["empty", "html", "cut short", "not text", "too deep"],
)
def test_a_body_that_is_not_json_is_refused(raw):
    with pytest.raises(RequestError, match="body isn't valid JSON"):
        parse(raw)


@pytest.mark.parametrize("answer", [write_query, build])
@pytest.mark.parametrize("sent", [None, [], "text", 1])
def test_a_body_that_is_not_an_object_is_refused(answer, sent):
    with pytest.raises(RequestError, match="must be a JSON object"):
        answer(sent)


@pytest.mark.parametrize("answer", [write_query, build])
@pytest.mark.parametrize("relation", [0, -1, 1.0, "1", True, None, [1]])
def test_an_invalid_relation_is_refused(body, answer, relation):
    sent = {"relation": relation}
    if answer is build:
        sent = body | sent

    with pytest.raises(RequestError, match="relation must be a positive"):
        answer(sent)


@pytest.mark.parametrize("answer", [write_query, build])
def test_a_missing_relation_is_refused(answer):
    with pytest.raises(RequestError, match="relation must be a positive"):
        answer({})


@pytest.mark.parametrize("response", [None, [], "{}"])
def test_a_response_that_is_not_an_object_is_refused(body, response):
    with pytest.raises(RequestError, match="response must be a JSON object"):
        build(body | {"response": response})


def test_a_missing_response_is_refused():
    with pytest.raises(RequestError, match="response must be a JSON object"):
        build({"relation": 1})


@pytest.mark.parametrize("direction", ["up", "", None, 1, ["south_to_north"]])
def test_an_invalid_direction_is_refused(body, direction):
    with pytest.raises(RequestError, match="direction must be one of south_"):
        build(body | {"direction": direction})


@pytest.mark.parametrize("other_ways", ["2-4", None, {}, [2], [["2-4"]]])
def test_other_ways_that_are_not_a_list_of_text_are_refused(body, other_ways):
    with pytest.raises(RequestError, match="other_ways must be a list"):
        build(body | {"other_ways": other_ways})


def test_an_unknown_branch_is_refused(body):
    with pytest.raises(RequestError, match="no branch with ID 2-9"):
        build(body | {"other_ways": ["2-9"]})


@pytest.mark.parametrize("answer", [write_query, build])
def test_an_unknown_field_is_refused(body, answer):
    sent = {"relation": 1} if answer is write_query else body

    with pytest.raises(RequestError, match="unknown field: other_way$"):
        answer(sent | {"other_way": "2-4"})
