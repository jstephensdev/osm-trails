"""Search a line for the points near a position."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import pairwise
from math import cos, radians

from .graph import meters
from .nearby import Grid
from .snapshot import Position


@dataclass(frozen=True)
class NearPoint:
    """The nearest point of one edge to a position."""

    away: float
    """Meters from the position."""
    point: Position
    along: float
    """Meters along the line from its start."""


def nearest_on_edge(
    position: Position, start: Position, end: Position
) -> tuple[float, Position]:
    """How far along an edge the nearest point is, and that point."""
    # Degrees of longitude are shorter than degrees of latitude.
    squeeze = cos(radians(position[1]))
    east, north = (end[0] - start[0]) * squeeze, end[1] - start[1]
    length = east**2 + north**2
    share = (
        (position[0] - start[0]) * squeeze * east
        + (position[1] - start[1]) * north
    ) / (length or 1)
    share = min(max(share, 0.0), 1.0)
    return share, (
        start[0] + share * (end[0] - start[0]),
        start[1] + share * (end[1] - start[1]),
    )


class IndexedLine:
    """A line that can be searched by position."""

    def __init__(self, coordinates: tuple[Position, ...]):
        """File each edge of the line by where it is."""
        self.coordinates = coordinates
        self.distances = [0.0]
        self._edges: Grid[int] = Grid(coordinates[0][1])
        for index, (start, end) in enumerate(pairwise(coordinates)):
            self.distances.append(self.distances[-1] + meters(start, end))
            self._edges.add(index, start, end)

    def within(self, position: Position, reach: float) -> Iterator[NearPoint]:
        """The nearest point of each edge no farther away than ``reach``.

        Edges are in line order, so an exact tie goes to the earlier one.
        ``reach`` is limited by the size of the grid's cells.
        """
        edges = sorted(set(self._edges.near(position)))
        return self.on_edges(position, reach, edges)

    def on_edges(
        self, position: Position, reach: float, edges: Iterable[int]
    ) -> Iterator[NearPoint]:
        """As ``within``, looking only at these edges."""
        for index in edges:
            start, end = self.coordinates[index : index + 2]
            share, point = nearest_on_edge(position, start, end)
            away = meters(position, point)
            if away <= reach:
                length = self.distances[index + 1] - self.distances[index]
                along = self.distances[index] + share * length
                yield NearPoint(away, point, along)
