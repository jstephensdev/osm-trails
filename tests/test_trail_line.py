import pytest
from trail_snapshots import DATA_DATE, RELATION, position, snapshot

from osm_trails import TrailDataError, build_line


def test_joins_a_reversed_way_into_one_line_running_south_to_north():
    data = snapshot(
        {1: (0, 0), 2: (0, 5), 3: (0, 10)},
        {100: [3, 2], 101: [1, 2]},
    )

    line = build_line(data, RELATION)

    assert line.coordinates == (
        position(0, 0),
        position(0, 5),
        position(0, 10),
    )


def at(*points):
    return tuple(position(*point) for point in points)


def straight_trail_with(extra_points, extra_ways):
    """Three ways in a row northward, plus whatever a test adds."""
    return snapshot(
        {1: (0, 0), 2: (0, 5), 3: (0, 10), 4: (0, 15), **extra_points},
        {100: [1, 2], 101: [2, 3], 102: [3, 4], **extra_ways},
    )


STRAIGHT = at((0, 0), (0, 5), (0, 10), (0, 15))


def test_records_the_date_of_the_map_data():
    line = build_line(straight_trail_with({}, {}), RELATION)

    assert line.data_date == DATA_DATE


def test_a_way_listed_twice_is_walked_once():
    data = straight_trail_with({}, {})
    (relation,) = [e for e in data["elements"] if e["type"] == "relation"]
    relation["members"].append({"type": "way", "ref": 101, "role": ""})

    assert build_line(data, RELATION).coordinates == STRAIGHT


def test_follows_ways_held_in_a_child_relation():
    data = straight_trail_with({}, {})
    (relation,) = [e for e in data["elements"] if e["type"] == "relation"]
    child = {"type": "relation", "id": 2, "members": relation["members"]}
    relation["members"] = [{"type": "relation", "ref": 2, "role": ""}]
    data["elements"].append(child)

    assert build_line(data, RELATION).coordinates == STRAIGHT


def test_follows_ways_held_in_a_child_of_a_child_relation():
    data = straight_trail_with({}, {})
    (relation,) = [e for e in data["elements"] if e["type"] == "relation"]
    ways = relation["members"]
    relation["members"] = [{"type": "relation", "ref": 2, "role": ""}]
    data["elements"] += [
        {
            "type": "relation",
            "id": 2,
            "members": [ways[0], {"type": "relation", "ref": 3, "role": ""}],
        },
        {"type": "relation", "id": 3, "members": ways[1:]},
    ]

    assert build_line(data, RELATION).coordinates == STRAIGHT


def test_preselects_the_shorter_of_two_ways():
    data = straight_trail_with({5: (2, 7.5)}, {103: [2, 5, 3]})

    line = build_line(data, RELATION)

    assert line.coordinates == STRAIGHT
    (branch,) = line.branches
    assert branch.ways == (
        at((0, 5), (0, 10)),
        at((0, 5), (2, 7.5), (0, 10)),
    )
    assert branch.other_chosen is False
    assert line.left_out == ()


def test_the_other_way_changes_the_line_when_chosen():
    data = straight_trail_with({5: (2, 7.5)}, {103: [2, 5, 3]})
    (branch,) = build_line(data, RELATION).branches

    line = build_line(data, RELATION, other_ways={branch.id})

    assert line.coordinates == at((0, 0), (0, 5), (2, 7.5), (0, 10), (0, 15))
    (chosen,) = line.branches
    assert (chosen.id, chosen.other_chosen) == (branch.id, True)


def test_takes_a_single_branch_id_as_text():
    data = straight_trail_with({5: (2, 7.5)}, {103: [2, 5, 3]})

    line = build_line(data, RELATION, other_ways="2-3")

    assert line == build_line(data, RELATION, other_ways=["2-3"])


def test_empty_text_chooses_no_branch():
    data = straight_trail_with({5: (2, 7.5)}, {103: [2, 5, 3]})

    assert build_line(data, RELATION, other_ways="").coordinates == STRAIGHT


def test_refuses_an_unknown_branch_id():
    # The only branch is 2-3.
    data = straight_trail_with({5: (2, 7.5)}, {103: [2, 5, 3]})

    with pytest.raises(ValueError, match="2-9"):
        build_line(data, RELATION, other_ways=["2-9"])


def test_leaves_out_and_lists_a_dead_end():
    line = build_line(
        straight_trail_with({6: (2, 5)}, {103: [2, 6]}), RELATION
    )

    assert line.coordinates == STRAIGHT
    (piece,) = line.left_out
    assert piece.meters == pytest.approx(219, abs=1)
    assert line.branches == ()
    assert line.gaps == ()


def test_leaves_out_and_lists_a_loose_piece_without_a_gap():
    line = build_line(
        straight_trail_with({7: (5, 7), 8: (5, 7.1)}, {103: [7, 8]}),
        RELATION,
    )

    assert line.coordinates == STRAIGHT
    (piece,) = line.left_out
    assert piece.meters == pytest.approx(11, abs=1)
    assert piece.position == position(5, 7)
    assert line.gaps == ()


@pytest.mark.parametrize(
    ("north", "length", "blocking"), [(10.5, 56, False), (12, 222, True)]
)
def test_joins_across_a_gap_and_reports_it(north, length, blocking):
    data = snapshot(
        {1: (0, 0), 2: (0, 10), 3: (0, north), 4: (0, 20)},
        {100: [1, 2], 101: [4, 3]},
    )

    line = build_line(data, RELATION)

    assert line.coordinates == at((0, 0), (0, 10), (0, north), (0, 20))
    (gap,) = line.gaps
    assert gap.edge == 1
    assert gap.meters == pytest.approx(length, abs=1)
    assert gap.blocking is blocking
    assert line.left_out == ()


def _drop_way(data):
    data["elements"] = [
        e for e in data["elements"] if (e["type"], e["id"]) != ("way", 101)
    ]


def _drop_node(data):
    data["elements"] = [
        e for e in data["elements"] if (e["type"], e["id"]) != ("node", 2)
    ]


def _cut_short(data):
    data["remark"] = "runtime error: Query timed out"


@pytest.mark.parametrize("damage", [_drop_way, _drop_node, _cut_short])
def test_refuses_an_incomplete_response(damage):
    data = straight_trail_with({}, {})
    damage(data)

    with pytest.raises(TrailDataError) as refused:
        build_line(data, RELATION)

    assert refused.value.code == "TRAIL_INCOMPLETE_DATA"


def test_refuses_a_response_without_the_relation():
    with pytest.raises(TrailDataError) as refused:
        build_line(straight_trail_with({}, {}), 999)

    assert refused.value.code == "TRAIL_RELATION_MISSING"


def test_refuses_ways_with_no_two_ends():
    data = snapshot({1: (0, 0), 2: (0, 5), 3: (5, 0)}, {100: [1, 2, 3, 1]})

    with pytest.raises(TrailDataError) as refused:
        build_line(data, RELATION)

    assert refused.value.code == "TRAIL_NO_LINE"
