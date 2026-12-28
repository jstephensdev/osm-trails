"""Choose which end of a line it starts from."""

from enum import StrEnum

from .snapshot import Position


class Direction(StrEnum):
    """Which way a line runs, judged by its two ends."""

    SOUTH_TO_NORTH = "south_to_north"
    NORTH_TO_SOUTH = "north_to_south"
    EAST_TO_WEST = "east_to_west"
    WEST_TO_EAST = "west_to_east"


def runs_backward(
    direction: Direction,
    start: tuple[Position, int],
    end: tuple[Position, int],
) -> bool:
    """Whether a line between these ends must be turned around.

    Each end is a position and its node ID, which settles which comes
    first when both are in the same place.
    """
    (west, south), node = start
    (other_west, other_south), other_node = end
    if direction in (Direction.SOUTH_TO_NORTH, Direction.NORTH_TO_SOUTH):
        backward = (south, west, node) > (other_south, other_west, other_node)
    else:
        backward = (west, south, node) > (other_west, other_south, other_node)
    descending = direction in (
        Direction.NORTH_TO_SOUTH,
        Direction.EAST_TO_WEST,
    )
    return backward != descending
