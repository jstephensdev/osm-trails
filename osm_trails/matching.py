"""Find saved places and stretches again on another line."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from math import ceil

from .graph import meters
from .indexed import IndexedLine, NearPoint
from .snapshot import Position

MATCH_METERS = 25

_STEP_METERS = 10
"""How often a stretch is checked against the other line."""

_AHEAD_METERS = 60
"""How far the other line may run on between two checks."""


@dataclass(frozen=True)
class LinePosition:
    """A place on a line: an edge and how far along it."""

    edge: int
    fraction: float


@dataclass(frozen=True)
class Placement:
    """Where a point falls on the new line."""

    position: LinePosition
    coordinate: Position
    meters: float
    """Distance along the line from its start."""


def _passes(found: Iterator[NearPoint]) -> list[NearPoint]:
    """The closest point each time the line goes by."""
    passes: list[list[NearPoint]] = []
    for point in sorted(found, key=lambda point: point.along):
        if passes and point.along - passes[-1][-1].along <= _AHEAD_METERS:
            passes[-1].append(point)
        else:
            passes.append([point])
    return [min(group, key=lambda point: point.away) for group in passes]


def _position_at(line: IndexedLine, along: float) -> LinePosition:
    last = len(line.coordinates) - 2
    edge = min(max(bisect_right(line.distances, along) - 1, 0), last)
    length = line.distances[edge + 1] - line.distances[edge]
    fraction = (along - line.distances[edge]) / length if length else 0.0
    fraction = min(max(fraction, 0.0), 1.0)
    if fraction > 1 - 1e-6 and edge < last:
        return LinePosition(edge + 1, 0.0)
    return LinePosition(edge, 0.0 if fraction < 1e-6 else fraction)


def _coordinate(line: tuple[Position, ...], at: LinePosition) -> Position:
    start, end = line[at.edge], line[at.edge + 1]
    return (
        start[0] + at.fraction * (end[0] - start[0]),
        start[1] + at.fraction * (end[1] - start[1]),
    )


def _samples(points: list[Position]) -> list[Position]:
    """A stretch with points added so none are far apart."""
    samples = points[:1]
    for start, end in pairwise(points):
        count = max(ceil(meters(start, end) / _STEP_METERS), 1)
        samples += [
            (
                start[0] + (end[0] - start[0]) * step / count,
                start[1] + (end[1] - start[1]) * step / count,
            )
            for step in range(1, count + 1)
        ]
    return samples


def _follow(
    samples: list[Position], line: IndexedLine, along: float, direction: int
) -> float | None:
    """Walk a line beside the samples, in order.

    Returns the distance along the line reached at the last sample, or
    none if the line leaves the samples.
    """
    for sample in samples[1:]:
        low, high = sorted(
            (
                along - direction * MATCH_METERS,
                along + direction * _AHEAD_METERS,
            )
        )
        first = max(bisect_left(line.distances, low) - 1, 0)
        last = min(
            bisect_right(line.distances, high), len(line.coordinates) - 1
        )
        best = min(
            (
                found
                for found in line.on_edges(
                    sample, MATCH_METERS, range(first, last)
                )
                if low <= found.along <= high
            ),
            key=lambda found: found.away,
            default=None,
        )
        if best is None:
            return None
        along = best.along
    return along


class LineMatcher:
    """A new line that places and stretches are looked for on."""

    def __init__(self, coordinates: tuple[Position, ...]):
        """Index the new line."""
        self._line = IndexedLine(coordinates)

    def point(
        self, coordinate: Position, near_meters: float
    ) -> Placement | None:
        """Where a saved point falls on the line, within 25 m.

        ``near_meters`` is how far along the old line it was. It picks
        between places where the new line passes more than once. If
        the old line ran the other way, measure from its other end.
        """
        passes = _passes(self._line.within(coordinate, MATCH_METERS))
        if not passes:
            return None
        best = min(passes, key=lambda one: abs(one.along - near_meters))
        return Placement(
            _position_at(self._line, best.along), best.point, best.along
        )

    def stretch(
        self,
        old: tuple[Position, ...],
        start: LinePosition,
        end: LinePosition,
    ) -> tuple[LinePosition, LinePosition] | None:
        """Where a stretch of an old line lies on this one.

        The whole stretch must be within 25 m, in order. Returns the new
        start and end, or none when it doesn't match or could be in more
        than one place.
        """
        first, last = sorted(
            (start, end), key=lambda one: (one.edge, one.fraction)
        )
        points = [
            _coordinate(old, first),
            *old[first.edge + 1 : last.edge + 1],
            _coordinate(old, last),
        ]
        samples = _samples(points)
        matches: list[tuple[float, float]] = []
        for begin in _passes(self._line.within(samples[0], MATCH_METERS)):
            for direction in (1, -1):
                reached = _follow(samples, self._line, begin.along, direction)
                if reached is None or not self._stays_beside(
                    begin.along, reached, points
                ):
                    continue
                if not any(
                    abs(begin.along - a) <= _AHEAD_METERS
                    and abs(reached - b) <= _AHEAD_METERS
                    for a, b in matches
                ):
                    matches.append((begin.along, reached))
        if len(matches) != 1:
            return None
        near_first, near_last = (
            _position_at(self._line, along) for along in matches[0]
        )
        if near_first == near_last:
            return None
        if first == start:
            return near_first, near_last
        return near_last, near_first

    def _stays_beside(
        self, begin: float, end: float, old: list[Position]
    ) -> bool:
        """Whether the matched part of this line never leaves the old one."""
        low, high = sorted((begin, end))
        first = _position_at(self._line, low)
        last = _position_at(self._line, high)
        matched = [
            _coordinate(self._line.coordinates, first),
            *self._line.coordinates[first.edge + 1 : last.edge + 1],
            _coordinate(self._line.coordinates, last),
        ]
        if begin > end:
            matched.reverse()
        beside = _follow(_samples(matched), IndexedLine(tuple(old)), 0.0, 1)
        return beside is not None
