import pytest
from trail_snapshots import RELATION, position, snapshot

from osm_trails import (
    TrailDataError,
    build_line,
    suggest_splits,
)

# The line runs due north from (0, 0) to (0, 100), with a node every 10.
TRAIL = {index + 1: (0, index * 10) for index in range(11)}


def suggestions(*features, paths=()):
    """Suggestions for made-up places and footpaths beside the line.

    A feature is (east, north, tags), or (corners, tags) for an area.
    A path is (highway, points), where a point is a trail node ID or an
    (east, north) pair.
    """
    data = snapshot(TRAIL, {100: list(TRAIL)})
    ids = iter(range(1000, 2000))

    def node(point, tags=None):
        longitude, latitude = position(*point)
        element = {
            "type": "node",
            "id": next(ids),
            "lon": longitude,
            "lat": latitude,
        }
        if tags:
            element["tags"] = tags
        data["elements"].append(element)
        return element["id"]

    def way(node_ids, tags):
        data["elements"].append(
            {"type": "way", "id": next(ids), "nodes": node_ids, "tags": tags}
        )

    shared: dict[tuple[float, float], int] = {}
    for highway, points in paths:
        node_ids = []
        for point in points:
            if not isinstance(point, int):
                if point not in shared:
                    shared[point] = node(point)
                point = shared[point]
            node_ids.append(point)
        way(node_ids, {"highway": highway})
    for feature in features:
        if len(feature) == 3:
            node(feature[:2], feature[2])
        else:
            corners = [node(corner) for corner in feature[0]]
            way([*corners, corners[0]], feature[1])
    return suggest_splits(data, build_line(data, RELATION))


TRAILHEAD = {"highway": "trailhead"}
PARKING = {"amenity": "parking"}


def test_suggests_a_trailhead_beside_the_line():
    (found,) = suggestions((0.5, 10, {**TRAILHEAD, "name": "Made-up Gate"}))

    assert (found.kind, found.name) == ("trailhead", "Made-up Gate")
    assert found.pin == position(0.5, 10)
    assert found.by_footpath is False
    assert found.walk_meters == pytest.approx(55, abs=1)
    assert found.split == pytest.approx(position(0, 10))
    assert found.split_meters == pytest.approx(1112, abs=1)


# Node 3 is on the line at (0, 20). This path leaves it due east.
def spur(to_east, highway="path"):
    return (highway, [3, (to_east, 20)])


def test_a_spur_splits_where_it_meets_the_line():
    (found,) = suggestions((10, 20, TRAILHEAD), paths=[spur(10)])

    assert found.by_footpath is True
    assert found.pin == position(10, 20)
    assert found.split == position(0, 20)
    assert found.split_meters == pytest.approx(2224, abs=2)
    assert found.walk_meters == pytest.approx(1095, abs=2)


def test_follows_a_footpath_across_several_ways():
    paths = [("path", [3, (3, 23)]), ("track", [(3, 23), (6, 20)])]

    (found,) = suggestions((6, 20, TRAILHEAD), paths=paths)

    assert found.split == position(0, 20)
    assert found.walk_meters == pytest.approx(939, abs=3)


@pytest.mark.parametrize(
    ("tags", "east", "suggested"),
    [
        pytest.param(PARKING, 7, True, id="lot within half a mile"),
        pytest.param(PARKING, 8, False, id="lot past half a mile"),
        pytest.param(TRAILHEAD, 43, True, id="trailhead within 3 miles"),
        pytest.param(TRAILHEAD, 45, False, id="trailhead past 3 miles"),
    ],
)
def test_limits_the_walk_by_kind(tags, east, suggested):
    found = suggestions((east, 20, tags), paths=[spur(east)])

    assert bool(found) is suggested


def test_needs_a_footpath_beyond_100_meters():
    assert suggestions((5, 20, PARKING)) == ()


def test_a_road_is_not_a_footpath():
    paths = [spur(5, "residential")]

    assert suggestions((5, 20, PARKING), paths=paths) == ()


def test_a_footpath_that_never_reaches_the_line_does_not_count():
    paths = [("path", [(1, 20), (5, 20)])]

    assert suggestions((5, 20, PARKING), paths=paths) == ()


@pytest.mark.parametrize(
    ("north", "connected"), [(20.2, True), (20.45, False)]
)
def test_a_lot_within_30_meters_of_a_footpath_is_connected(north, connected):
    found = suggestions((5, north, PARKING), paths=[spur(5)])

    assert bool(found) is connected


@pytest.mark.parametrize("access", ["private", "customers", "no"])
def test_leaves_out_closed_parking(access):
    lot = (0.5, 20, {**PARKING, "access": access})

    assert suggestions(lot) == ()


@pytest.mark.parametrize(
    ("tags", "not_stated"),
    [
        (PARKING, True),
        ({**PARKING, "access": "yes"}, False),
        (TRAILHEAD, False),
    ],
)
def test_marks_parking_that_states_no_access(tags, not_stated):
    (found,) = suggestions((0.5, 20, tags))

    assert found.access_not_stated is not_stated


def test_a_lot_drawn_as_an_area_is_measured_from_its_edge():
    corners = [(0.8, 20), (2.8, 20), (2.8, 21), (0.8, 21)]

    (found,) = suggestions((corners, PARKING))

    assert found.kind == "parking"
    assert found.pin == pytest.approx(position(1.8, 20.5))
    assert found.walk_meters == pytest.approx(88, abs=1)


def test_reads_tags_from_a_node_already_listed_without_them():
    longitude, latitude = position(0, 20)
    data = snapshot(TRAIL, {100: list(TRAIL)})
    data["elements"].append(
        {
            "type": "node",
            "id": 3,
            "lon": longitude,
            "lat": latitude,
            "tags": TRAILHEAD,
        }
    )

    (found,) = suggest_splits(data, build_line(data, RELATION))

    assert found.id == "node/3"
    assert found.walk_meters == 0


def test_lists_suggestions_from_south_to_north():
    found = suggestions(
        (0.5, 80, TRAILHEAD), (0.5, 10, TRAILHEAD), (0.5, 40, PARKING)
    )

    assert [one.pin for one in found] == [
        position(0.5, 10),
        position(0.5, 40),
        position(0.5, 80),
    ]


def test_refuses_an_area_with_a_missing_corner():
    data = snapshot(TRAIL, {100: list(TRAIL)})
    line = build_line(data, RELATION)
    data["elements"].append(
        {"type": "way", "id": 500, "nodes": [501], "tags": PARKING}
    )

    with pytest.raises(TrailDataError) as refused:
        suggest_splits(data, line)

    assert refused.value.code == "TRAIL_INCOMPLETE_DATA"
