"""Choose the route through each piece of the network, and join them."""

from collections.abc import Mapping
from itertools import pairwise

from .graph import Graph, meters, pieces, route_to, shortest_routes
from .snapshot import Position

Route = list[int]


def route_meters(graph: Graph, route: Route) -> float:
    """The length of a route that follows the graph."""
    return sum(graph[start][end] for start, end in pairwise(route))


def _end_to_end(graph: Graph, piece: list[int]) -> Route:
    """The route between the two dead ends that are farthest apart."""
    ends = [node for node in piece if len(graph[node]) == 1]
    longest = -1.0
    route: Route = []
    for index, end in enumerate(ends):
        distances, previous = shortest_routes(graph, end)
        for other in ends[index + 1 :]:
            if distances[other] > longest:
                longest = distances[other]
                route = route_to(previous, other)
    return route


def piece_routes(graph: Graph) -> list[Route]:
    """One route for each piece that has two ends, longest first."""
    routes = [_end_to_end(graph, piece) for piece in pieces(graph)]
    return sorted(
        (route for route in routes if route),
        key=lambda route: route_meters(graph, route),
        reverse=True,
    )


def join_routes(
    graph: Graph, positions: Mapping[int, Position], routes: list[Route]
) -> list[Route]:
    """Order the pieces that continue the longest one, end to end.

    A piece continues the line when one of its ends faces an end of the
    line and it is longer than the space between them. Anything else is a
    loose piece, not part of the trail.
    """
    chain = [routes[0]]
    waiting = routes[1:]
    while waiting:
        head, tail = positions[chain[0][0]], positions[chain[-1][-1]]
        # Distance, whether it goes before the line, and which way round.
        candidates: list[tuple[float, bool, Route, Route]] = []
        for route in waiting:
            for oriented in (route, route[::-1]):
                first = positions[oriented[0]]
                last = positions[oriented[-1]]
                candidates += (
                    (meters(tail, first), False, oriented, route),
                    (meters(last, head), True, oriented, route),
                )
        fitting = [
            candidate
            for candidate in candidates
            if route_meters(graph, candidate[3]) > candidate[0]
        ]
        if not fitting:
            break
        _, before, oriented, route = min(fitting, key=lambda c: c[0])
        chain.insert(0 if before else len(chain), oriented)
        waiting.remove(route)
    return chain
