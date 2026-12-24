"""The ways as a network of nodes, and the shortest routes through it."""

from collections.abc import Collection
from heapq import heappop, heappush
from itertools import count, pairwise
from math import asin, cos, radians, sin, sqrt

from .snapshot import Position, Snapshot

Graph = dict[int, dict[int, float]]
"""Each node's neighbors, with the distance to each in meters."""

Edge = frozenset[int]

_EARTH_RADIUS_METERS = 6_371_008.8


def meters(start: Position, end: Position) -> float:
    """The distance over the ground between two positions."""
    latitude = radians(start[1])
    other = radians(end[1])
    half = (
        sin((other - latitude) / 2) ** 2
        + cos(latitude) * cos(other) * sin(radians(end[0] - start[0]) / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_METERS * asin(sqrt(half))


def build_graph(snapshot: Snapshot) -> Graph:
    """Join ways where they share a node.

    Neighbors keep member order, which settles routes of equal length.
    """
    graph: Graph = {}
    for way in snapshot.ways:
        for start, end in pairwise(way):
            if start == end:
                continue
            length = meters(snapshot.positions[start], snapshot.positions[end])
            graph.setdefault(start, {})[end] = length
            graph.setdefault(end, {})[start] = length
    return graph


def without(graph: Graph, edges: Collection[Edge]) -> Graph:
    """The graph with some edges taken out."""
    return {
        node: {
            neighbor: length
            for neighbor, length in neighbors.items()
            if frozenset((node, neighbor)) not in edges
        }
        for node, neighbors in graph.items()
    }


def pieces(graph: Graph) -> list[list[int]]:
    """The groups of nodes joined to each other."""
    seen: set[int] = set()
    found = []
    for start in graph:
        if start in seen:
            continue
        piece = [start]
        seen.add(start)
        for node in piece:
            for neighbor in graph[node]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    piece.append(neighbor)
        found.append(piece)
    return found


def shortest_routes(
    graph: Graph, source: int
) -> tuple[dict[int, float], dict[int, int]]:
    """Distance to every reachable node, and the node before each one."""
    distances = {source: 0.0}
    previous: dict[int, int] = {}
    order = count()
    queue = [(0.0, next(order), source)]
    while queue:
        distance, _, node = heappop(queue)
        if distance > distances[node]:
            continue
        for neighbor, length in graph[node].items():
            through = distance + length
            if through < distances.get(neighbor, float("inf")):
                distances[neighbor] = through
                previous[neighbor] = node
                heappush(queue, (through, next(order), neighbor))
    return distances, previous


def route_to(previous: dict[int, int], end: int) -> list[int]:
    """The nodes of the route that ends at a node."""
    route = [end]
    while route[-1] in previous:
        route.append(previous[route[-1]])
    return route[::-1]
