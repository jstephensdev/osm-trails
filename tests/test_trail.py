import io
import json
from pathlib import Path

import pytest

from osm_trails import (
    TrailDataError,
    build_line,
    build_trail,
    overpass_query,
    suggest_splits,
)
from osm_trails.__main__ import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "response.json"


@pytest.fixture
def data():
    return json.loads(EXAMPLE.read_text())


def of_kind(geojson, kind):
    return [
        one for one in geojson["features"] if one["properties"]["kind"] == kind
    ]


def test_builds_the_line_and_its_splits_in_one_call(data):
    trail = build_trail(data, 1)

    assert trail.line == build_line(data, 1)
    assert trail.splits == suggest_splits(data, trail.line)
    assert [one.name for one in trail.splits] == ["South Gate", "Example Lot"]
    # 0.025 degrees of latitude.
    assert trail.length_meters == pytest.approx(2780, abs=1)


def test_writes_every_part_of_the_trail_as_geojson(data):
    trail = build_trail(data, 1)

    geojson = json.loads(json.dumps(trail.to_geojson()))

    (line,) = of_kind(geojson, "trail")
    assert line["geometry"]["coordinates"] == [
        list(point) for point in trail.coordinates
    ]
    assert line["properties"]["attribution"] == "© OpenStreetMap contributors"
    (gap,) = of_kind(geojson, "gap")
    assert gap["geometry"]["coordinates"] == [[20.0, 10.015], [20.0, 10.0155]]
    assert gap["properties"]["blocking"] is False
    assert len(of_kind(geojson, "left_out")) == 1
    (parking,) = of_kind(geojson, "parking")
    assert parking["geometry"]["coordinates"] == [20.004, 10.02]
    assert parking["properties"]["split"] == [20.0, 10.02]


def test_geojson_shows_the_way_the_line_does_not_take(data):
    trail = build_trail(data, 1)
    (branch,) = trail.line.branches

    other = build_trail(data, 1, other_ways=[branch.id])

    for one, unused in ((trail, branch.ways[1]), (other, branch.ways[0])):
        (feature,) = of_kind(one.to_geojson(), "branch")
        assert feature["properties"]["id"] == branch.id
        assert feature["geometry"]["coordinates"] == [
            list(point) for point in unused
        ]
    assert other.length_meters > trail.length_meters


def test_an_error_explains_itself(data):
    with pytest.raises(TrailDataError, match="doesn't hold the relation"):
        build_trail(data, 999)


def test_the_query_asks_for_the_relation():
    assert "rel(123)->.top;" in overpass_query(123)


def test_the_query_follows_child_relations_to_every_level():
    query = overpass_query(123)

    assert "(.top; .top >>;)->.all;\nrel.all->.rels;\n" in query


def test_command_prints_the_query(capsys):
    assert main(["query", "123"]) == 0

    assert capsys.readouterr().out == overpass_query(123)


@pytest.mark.parametrize("piped", [True, False])
def test_command_writes_geojson(data, piped, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(EXAMPLE.read_text()))

    assert main(["build", "1", *([] if piped else [str(EXAMPLE)])]) == 0

    printed = capsys.readouterr()
    assert json.loads(printed.out) == build_trail(data, 1).to_geojson()
    assert printed.err == (
        "2.8 km, gaps: 1, branches: 1, left out: 1, suggested splits: 2\n"
    )


@pytest.mark.parametrize("response", ["<html>", "[]", "{}"])
def test_command_reports_a_bad_response(response, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(response))

    assert main(["build", "1"]) == 1

    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("osm-trails: ")


def test_command_reports_an_unknown_branch_id(capsys):
    assert main(["build", "1", str(EXAMPLE), "--other-way", "2-9"]) == 1

    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err == "osm-trails: no branch with ID 2-9\n"
