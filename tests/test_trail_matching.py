import pytest
from trail_snapshots import position

from osm_trails import LineMatcher, LinePosition

# One unit is about 111 m, so 0.135 is 15 m and 0.36 is 40 m.


def line(*points):
    return tuple(position(*point) for point in points)


def northward(east=0.0, to=40, step=5):
    return line(*((east, north) for north in range(0, to + 1, step)))


def at(edge, fraction=0.0):
    return LinePosition(edge, fraction)


def moved(old, new, start, end):
    return LineMatcher(new).stretch(old, start, end)


def heights(new, matched):
    """How far north each matched end is, in units."""
    found = []
    for one in matched:
        low, high = new[one.edge], new[one.edge + 1]
        latitude = low[1] + one.fraction * (high[1] - low[1])
        found.append((latitude - 10) * 1000)
    return pytest.approx(found, abs=0.05)


def assert_at(matched, *expected):
    assert [one.edge for one in matched] == [one.edge for one in expected]
    assert [one.fraction for one in matched] == pytest.approx(
        [one.fraction for one in expected], abs=1e-4
    )


def test_keeps_the_positions_on_the_same_line():
    old = northward()

    assert_at(moved(old, old, at(1), at(4, 0.5)), at(1), at(4, 0.5))


def test_finds_the_positions_on_a_line_with_other_points():
    new = northward(east=0.135, step=4)

    start, end = moved(northward(), new, at(1), at(4, 0.5))

    assert heights(new, (start, end)) == [5, 22.5]


def test_does_not_move_a_stretch_more_than_25_meters_away():
    assert moved(northward(), northward(east=0.36), at(1), at(4)) is None


def test_keeps_which_end_the_hike_started_from():
    new = tuple(reversed(northward()))

    start, end = moved(northward(), new, at(1), at(4))

    assert heights(new, (start, end)) == [5, 20]


# The new line leaves the old one between 15 and 25 units north.
REROUTED = line((0, 0), (0, 15), (3, 18), (3, 22), (0, 25), (0, 40))


@pytest.mark.parametrize(
    ("start", "end", "carried"),
    [
        pytest.param(at(0), at(2), True, id="before the reroute"),
        pytest.param(at(6), at(7, 1), True, id="after the reroute"),
        pytest.param(at(1), at(7), False, id="across the reroute"),
    ],
)
def test_needs_the_whole_stretch_to_match(start, end, carried):
    assert (moved(northward(), REROUTED, start, end) is not None) is carried


def test_does_not_move_a_stretch_the_new_line_takes_a_detour_from():
    detour = line((0, 0), (0, 20), (3, 20), (0, 20.1), (0, 40))

    assert moved(northward(), detour, at(1), at(7)) is None


def test_does_not_move_a_stretch_past_the_end_of_a_shortened_line():
    assert moved(northward(), northward(to=30), at(1), at(7)) is None


# North to 20, a loop out to the east, back over 20 to 15, then west.
TWICE = line((0, 0), (0, 20), (4, 20), (4, 15), (0, 15), (0, 20), (-4, 20))


def test_does_not_guess_between_two_passes_of_the_same_ground():
    old = line((0, 16), (0, 19))

    assert moved(old, TWICE, at(0), at(0, 1)) is None


def test_follows_the_order_of_a_stretch_through_ground_walked_twice():
    old = line((0, 5), (0, 20), (4, 20))

    assert_at(moved(old, TWICE, at(0), at(1, 1)), at(0, 0.25), at(2))


@pytest.mark.parametrize(("east", "placed"), [(0.135, True), (0.36, False)])
def test_places_a_point_within_25_meters(east, placed):
    found = LineMatcher(northward()).point(position(east, 12), 0)

    assert (found is not None) is placed


def test_places_a_point_on_the_pass_nearest_where_it_was():
    matcher = LineMatcher(TWICE)

    first = matcher.point(position(0, 17), 1900)
    second = matcher.point(position(0, 17), 5200)

    assert (first.position.edge, second.position.edge) == (0, 4)
    assert first.meters == pytest.approx(1890, abs=5)
    assert second.coordinate == pytest.approx(position(0, 17))
