"""Find the places where the trail can go two ways."""

from dataclasses import dataclass
from itertools import pairwise

from .graph import Graph, pieces, route_to, shortest_routes, without
from .routes import Route


@dataclass(frozen=True)
class Fork:
    """Two ways between the same two nodes of a route."""

    start: int
    end: int
    shorter: Route
    other: Route

    @property
    def id(self) -> str:
        """A name that stays the same while the two nodes do."""
        low, high = sorted((self.start, self.end))
        return f"{low}-{high}"


def _rejoins(remainder: Graph, route: Route) -> list[tuple[int, int]]:
    """Stretches of the route that other ways leave and come back to."""
    places = {node: index for index, node in enumerate(route)}
    spans = []
    for piece in pieces(remainder):
        touched = [places[node] for node in piece if node in places]
        if len(touched) > 1:
            spans.append((min(touched), max(touched)))
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def find_forks(graph: Graph, route: Route) -> list[Fork]:
    """Every place with a second way around part of the shortest route."""
    used = {frozenset(edge) for edge in pairwise(route)}
    remainder = without(graph, used)
    forks = []
    for start, end in _rejoins(remainder, route):
        first, last = route[start], route[end]
        distances, previous = shortest_routes(remainder, first)
        if last in distances:
            forks.append(
                Fork(
                    first,
                    last,
                    route[start : end + 1],
                    route_to(previous, last),
                )
            )
    return forks
