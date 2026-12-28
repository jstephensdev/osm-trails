import json

import pytest
from trail_snapshots import RELATION, position, snapshot

from osm_trails import (
    Direction,
    Trail,
    TrailLine,
    build_line,
    build_trail,
    suggest_splits,
)
from osm_trails.__main__ import main


def at(*points):
    return tuple(position(*point) for point in points)


def test_runs_north_to_south_when_asked():
    data = snapshot({1: (0, 0), 2: (0, 5), 3: (0, 10)}, {100: [1, 2, 3]})

    line = build_line(data, RELATION, direction="north_to_south")

    assert line.coordinates == at((0, 10), (0, 5), (0, 0))


# A gap from 10 to 12, a branch from 0 to 5 and a dead end at 10.
MIXED = snapshot(
    {
        1: (0, -5),
        2: (0, 0),
        3: (0, 5),
        4: (0, 10),
        5: (0, 12),
        6: (0, 20),
        7: (2, 2.5),
        8: (1, 5),
    },
    {100: [1, 2, 3, 4], 101: [5, 6], 102: [2, 7, 3], 103: [3, 8]},
)


def test_runs_south_to_north_by_default():
    line = build_line(MIXED, RELATION)

    assert line == build_line(MIXED, RELATION, direction="south_to_north")
    assert line.coordinates[0] == position(0, -5)


def test_opposite_directions_mirror_each_other():
    north = build_line(MIXED, RELATION)
    south = build_line(MIXED, RELATION, direction="north_to_south")

    assert south.coordinates == north.coordinates[::-1]
    assert (north.gaps[0].edge, south.gaps[0].edge) == (3, 1)
    for line in (north, south):
        (gap,) = line.gaps
        assert gap.meters == pytest.approx(222, abs=1)
    (branch,) = south.branches
    assert branch.ways == (
        at((0, 5), (0, 0)),
        at((0, 5), (2, 2.5), (0, 0)),
    )
    (piece,) = south.left_out
    assert piece.position == position(0, 5)
    assert south.left_out == north.left_out


def test_a_branch_id_works_in_the_opposite_direction():
    (branch,) = build_line(MIXED, RELATION).branches

    line = build_line(MIXED, RELATION, [branch.id], "north_to_south")

    assert line.coordinates == at(
        (0, 20), (0, 12), (0, 10), (0, 5), (2, 2.5), (0, 0), (0, -5)
    )
    (chosen,) = line.branches
    assert (chosen.id, chosen.other_chosen) == (branch.id, True)


def test_splits_follow_the_direction():
    data = snapshot({1: (0, 0), 2: (0, 100)}, {100: [1, 2]})
    for node, north in ((11, 10), (12, 40), (13, 80)):
        longitude, latitude = position(0.5, north)
        data["elements"].append(
            {
                "type": "node",
                "id": node,
                "lon": longitude,
                "lat": latitude,
                "tags": {"highway": "trailhead"},
            }
        )

    line = build_line(data, RELATION, direction="north_to_south")
    found = suggest_splits(data, line)

    assert [one.id for one in found] == ["node/13", "node/12", "node/11"]
    # 20, 60 and 90 units from the northern end.
    assert [one.split_meters for one in found] == pytest.approx(
        [2224, 6672, 10007], abs=2
    )


# Falling from northwest to southeast, so comparing the wrong axis would
# start at the wrong end.
@pytest.mark.parametrize(
    ("direction", "start"),
    [
        ("south_to_north", (5, 0)),
        ("north_to_south", (0, 10)),
        ("west_to_east", (0, 10)),
        ("east_to_west", (5, 0)),
    ],
)
def test_starts_at_the_chosen_end(direction, start):
    data = snapshot({1: (0, 10), 2: (5, 0)}, {100: [1, 2]})

    line = build_line(data, RELATION, direction=direction)

    assert line.coordinates[0] == position(*start)


@pytest.mark.parametrize("nodes", [[1, 2], [2, 1]])
@pytest.mark.parametrize(
    ("direction", "end", "start"),
    [
        ("south_to_north", (10, 0), (0, 0)),
        ("north_to_south", (10, 0), (10, 0)),
        ("west_to_east", (0, 10), (0, 0)),
        ("east_to_west", (0, 10), (0, 10)),
    ],
)
def test_ends_that_tie_use_the_other_axis(direction, end, start, nodes):
    data = snapshot({1: (0, 0), 2: end}, {100: nodes})

    line = build_line(data, RELATION, direction=direction)

    assert line.coordinates[0] == position(*start)


@pytest.mark.parametrize("nodes", [[1, 2, 3, 4], [4, 3, 2, 1]])
@pytest.mark.parametrize(
    ("direction", "second"),
    [
        ("south_to_north", (0, 5)),
        ("north_to_south", (5, 5)),
        ("west_to_east", (0, 5)),
        ("east_to_west", (5, 5)),
    ],
)
def test_ends_in_one_place_start_by_node_id(direction, second, nodes):
    # Nodes 1 and 4 are both ends, in the same place but not joined.
    data = snapshot({1: (0, 0), 2: (0, 5), 3: (5, 5), 4: (0, 0)}, {100: nodes})

    line = build_line(data, RELATION, direction=direction)

    assert line.coordinates[1] == position(*second)


@pytest.mark.parametrize("direction", ["sideways", "", None])
def test_refuses_an_unknown_direction(direction):
    with pytest.raises(ValueError, match="is not a valid Direction"):
        build_line(MIXED, RELATION, direction=direction)


@pytest.mark.parametrize("direction", list(Direction))
def test_the_output_states_its_direction(direction):
    trail = build_trail(MIXED, RELATION, direction=direction)

    assert trail.line.direction is direction
    assert trail.line == build_line(MIXED, RELATION, direction=direction.value)
    (feature,) = [
        one
        for one in trail.to_geojson()["features"]
        if one["properties"]["kind"] == "trail"
    ]
    assert feature["properties"]["direction"] == direction.value


def test_a_line_made_without_a_direction_runs_south_to_north():
    line = TrailLine("2026-01-02", at((0, 0), (0, 5)), (), (), ())

    assert line.direction is Direction.SOUTH_TO_NORTH


@pytest.fixture
def response(tmp_path):
    path = tmp_path / "response.json"
    path.write_text(json.dumps(MIXED))
    return str(path)


@pytest.mark.parametrize("direction", list(Direction))
def test_command_takes_a_direction(direction, response, capsys):
    arguments = ["build", "1", response, "--direction", direction.value]

    assert main(arguments) == 0

    trail = build_trail(MIXED, RELATION, direction=direction)
    assert json.loads(capsys.readouterr().out) == trail.to_geojson()


def test_command_refuses_an_unknown_direction(response, capsys):
    with pytest.raises(SystemExit) as refused:
        main(["build", "1", response, "--direction", "sideways"])

    assert refused.value.code == 2
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "invalid choice: 'sideways'" in printed.err


@pytest.mark.parametrize(
    ("direction", "end", "start"),
    [
        ("south_to_north", (10, 0), (0, 0)),
        ("north_to_south", (10, 0), (10, 0)),
        ("west_to_east", (0, 10), (0, 0)),
        ("east_to_west", (0, 10), (0, 10)),
    ],
)
def test_a_tie_uses_the_other_axis_before_the_node_id(direction, end, start):
    # The lower node ID is at the far end, so using it would be wrong.
    data = snapshot({1: end, 2: (0, 0)}, {100: [1, 2]})

    line = build_line(data, RELATION, direction=direction)

    assert line.coordinates[0] == position(*start)


def test_a_line_made_with_a_text_direction_can_be_written():
    ends = at((0, 5), (0, 0))
    line = TrailLine("2026-01-02", ends, (), (), (), "north_to_south")

    (feature,) = Trail(line, ()).to_geojson()["features"]

    assert feature["properties"]["direction"] == "north_to_south"
