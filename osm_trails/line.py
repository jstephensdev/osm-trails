"""Join a route relation into one line."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from .branches import Fork, find_forks
from .direction import Direction, runs_backward
from .graph import Edge, Graph, build_graph, meters, pieces, without
from .routes import Route, join_routes, piece_routes
from .snapshot import (
    Position,
    Response,
    TrailDataError,
    TrailErrorCode,
    read_response,
    read_snapshot,
)

ACCEPTABLE_GAP_METERS = 100


@dataclass(frozen=True)
class Gap:
    """A straight join where the line can't be followed."""

    edge: int
    """The line runs from coordinates[edge] to coordinates[edge + 1]."""
    meters: float

    @property
    def blocking(self) -> bool:
        """Whether the gap is too long to accept."""
        return self.meters > ACCEPTABLE_GAP_METERS


@dataclass(frozen=True)
class Branch:
    """A place with two ways. The first is the shorter one."""

    id: str
    ways: tuple[tuple[Position, ...], tuple[Position, ...]]
    other_chosen: bool


@dataclass(frozen=True)
class LeftOut:
    """A dead end or loose piece that isn't part of the line."""

    position: Position
    meters: float


@dataclass(frozen=True)
class TrailLine:
    """The trail as one line, and what to check about it."""

    data_date: str
    coordinates: tuple[Position, ...]
    gaps: tuple[Gap, ...]
    branches: tuple[Branch, ...]
    left_out: tuple[LeftOut, ...]
    direction: Direction = Direction.SOUTH_TO_NORTH


def _edges(route: Route) -> set[Edge]:
    return {frozenset(edge) for edge in pairwise(route)}


def _take_other_way(route: Route, fork: Fork) -> Route:
    start, end = sorted((route.index(fork.start), route.index(fork.end)))
    other = fork.other if route[start] == fork.start else fork.other[::-1]
    return route[:start] + other + route[end + 1 :]


def _left_out(
    graph: Graph, positions: Mapping[int, Position], used: set[Edge]
) -> tuple[LeftOut, ...]:
    rest = without(graph, used)
    found = []
    for piece in pieces(rest):
        length = sum(sum(rest[node].values()) for node in piece) / 2
        if length:
            # Its southern end, so the place doesn't depend on way order.
            south = min(
                (positions[node] for node in piece),
                key=lambda position: position[1],
            )
            found.append(LeftOut(south, length))
    return tuple(sorted(found, key=lambda piece: piece.position[1]))


def build_line(
    data: Mapping[str, Any],
    relation: int,
    other_ways: Collection[str] = (),
    direction: Direction | str = Direction.SOUTH_TO_NORTH,
) -> TrailLine:
    """Build the trail line of one relation in an Overpass response.

    ``other_ways`` holds the IDs of branches to take the longer way at.
    ``direction`` chooses which end the line starts from.
    """
    direction = Direction(direction)
    response = read_response(data)
    return line_from(response, relation, other_ways, direction)


def line_from(
    response: Response,
    relation: int,
    other_ways: Collection[str],
    direction: Direction,
) -> TrailLine:
    """As ``build_line``, for a response that has been checked."""
    if isinstance(other_ways, str):
        other_ways = [other_ways] if other_ways else []
    snapshot = read_snapshot(response, relation)
    positions = snapshot.positions
    graph = build_graph(snapshot)
    routes = piece_routes(graph)
    if not routes:
        raise TrailDataError(TrailErrorCode.TRAIL_NO_LINE)
    chain = join_routes(graph, positions, routes)
    first, last = chain[0][0], chain[-1][-1]
    if runs_backward(
        direction, (positions[first], first), (positions[last], last)
    ):
        chain = [route[::-1] for route in reversed(chain)]

    used: set[Edge] = set()
    branches = []
    for index, route in enumerate(chain):
        for fork in find_forks(graph, route):
            chosen = fork.id in other_ways
            used |= _edges(fork.shorter) | _edges(fork.other)
            branches.append(
                Branch(
                    fork.id,
                    (
                        tuple(positions[node] for node in fork.shorter),
                        tuple(positions[node] for node in fork.other),
                    ),
                    chosen,
                )
            )
            if chosen:
                chain[index] = _take_other_way(chain[index], fork)
        used |= _edges(chain[index])

    unknown = set(other_ways) - {branch.id for branch in branches}
    if unknown:
        raise ValueError(f"no branch with ID {', '.join(sorted(unknown))}")

    coordinates: list[Position] = []
    gaps = []
    for route in chain:
        if coordinates:
            length = meters(coordinates[-1], positions[route[0]])
            gaps.append(Gap(len(coordinates) - 1, length))
        coordinates += [positions[node] for node in route]

    return TrailLine(
        snapshot.data_date,
        tuple(coordinates),
        tuple(gaps),
        tuple(branches),
        _left_out(graph, positions, used),
        direction,
    )
