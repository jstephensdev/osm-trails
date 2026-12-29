import json
from pathlib import Path

import pytest

from api.service import build, write_query
from osm_trails import build_trail, overpass_query

EXAMPLE = Path(__file__).parents[1] / "examples" / "response.json"


@pytest.fixture
def data():
    return json.loads(EXAMPLE.read_text())


def sent(result):
    """The result as a client receives it."""
    return json.loads(json.dumps(result))


def points(positions):
    return [list(position) for position in positions]


def test_query_returns_the_overpass_query():
    assert write_query({"relation": 123}) == {"query": overpass_query(123)}


def test_build_returns_every_part_of_the_trail(data):
    trail = build_trail(data, 1)
    (gap,) = trail.line.gaps
    (branch,) = trail.line.branches
    (piece,) = trail.line.left_out

    result = sent(build({"relation": 1, "response": data}))

    assert result["data_date"] == "2026-01-02T03:04:05Z"
    assert result["coordinates"] == points(trail.coordinates)
    assert result["gaps"] == [
        {"edge": gap.edge, "meters": gap.meters, "blocking": False}
    ]
    assert result["branches"] == [
        {
            "id": branch.id,
            "ways": [points(way) for way in branch.ways],
            "other_chosen": False,
        }
    ]
    assert result["left_out"] == [
        {"position": list(piece.position), "meters": piece.meters}
    ]
    assert result["splits"] == [
        {
            "id": split.id,
            "kind": split.kind.value,
            "name": split.name,
            "pin": list(split.pin),
            "split": list(split.split),
            "split_meters": split.split_meters,
            "walk_meters": split.walk_meters,
            "by_footpath": split.by_footpath,
            "access_not_stated": split.access_not_stated,
        }
        for split in trail.splits
    ]


def test_build_returns_the_name_and_only_the_documented_fields(data):
    result = build({"relation": 1, "response": data})

    assert result["name"] == "Example Trail"
    assert set(result) == {
        "name",
        "data_date",
        "coordinates",
        "gaps",
        "branches",
        "left_out",
        "splits",
    }


@pytest.mark.parametrize(
    "tags", [None, {}, {"name": ""}, {"name": " "}, {"name": 5}, ["name"]]
)
def test_the_name_is_null_when_the_relation_has_none(data, tags):
    (relation,) = [
        one for one in data["elements"] if one["type"] == "relation"
    ]
    del relation["tags"]
    if tags is not None:
        relation["tags"] = tags

    assert build({"relation": 1, "response": data})["name"] is None


def test_the_name_is_the_relations_own(data):
    other = {"type": "relation", "id": 2, "members": []}
    way = {"type": "way", "id": 1, "nodes": []}
    for element in (other, way):
        element["tags"] = {"name": "Another Trail"}
        data["elements"].insert(0, element)

    result = build({"relation": 1, "response": data})

    assert result["name"] == "Example Trail"


def test_build_takes_the_direction_and_the_other_ways(data):
    (branch,) = build_trail(data, 1).line.branches
    expected = build_trail(data, 1, [branch.id], "north_to_south")

    result = sent(
        build(
            {
                "relation": 1,
                "response": data,
                "direction": "north_to_south",
                "other_ways": [branch.id],
            }
        )
    )

    assert result["coordinates"] == points(expected.coordinates)
    assert result["branches"][0]["other_chosen"] is True
