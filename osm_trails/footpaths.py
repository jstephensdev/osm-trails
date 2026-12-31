"""Walk the mapped footpaths out from the trail line."""

from collections.abc import Mapping
from heapq import heapify, heappop, heappush
from itertools import pairwise

from .graph import meters
from .nearby import Grid
from .snapshot import Node, Position, Way, node_positions

FOOTPATHS = frozenset(
    ("path", "footway", "steps", "track", "bridleway", "pedestrian", "service")
)

CONNECTED_METERS = 30
"""A place this near a footpath is taken to open onto it."""


class Footpaths:
    """How far each footpath node is from the line, and where it leaves."""

    def __init__(
        self,
        nodes: Mapping[int, Node],
        ways: Mapping[int, Way],
        line: tuple[Position, ...],
    ):
        """Walk outward from every footpath node that is on the line."""
        positions: dict[int, Position] = {}
        neighbors: dict[int, dict[int, float]] = {}
        for way in ways.values():
            if way.tags.get("highway") not in FOOTPATHS:
                continue
            placed = node_positions(nodes, way.nodes)
            for node, position in zip(way.nodes, placed, strict=True):
                positions[node] = position
                neighbors.setdefault(node, {})
            for start, end in pairwise(way.nodes):
                length = meters(positions[start], positions[end])
                neighbors[start][end] = length
                neighbors[end][start] = length

        on_line = {position: index for index, position in enumerate(line)}
        # For each node: the walk to the line and the line point it meets.
        self._walks: dict[int, tuple[float, int]] = {
            node: (0.0, on_line[position])
            for node, position in positions.items()
            if position in on_line
        }
        queue = [(walk, node) for node, (walk, _) in self._walks.items()]
        heapify(queue)
        while queue:
            walk, node = heappop(queue)
            if walk > self._walks[node][0]:
                continue
            for neighbor, length in neighbors[node].items():
                through = walk + length
                known = self._walks.get(neighbor)
                if known is None or through < known[0]:
                    self._walks[neighbor] = (through, self._walks[node][1])
                    heappush(queue, (through, neighbor))

        self._positions = positions
        self._grid: Grid[int] = Grid(line[0][1])
        for node in self._walks:
            self._grid.add(node, positions[node])

    def walk_from(
        self, corners: tuple[Position, ...]
    ) -> tuple[float, int] | None:
        """The shortest walk from a place to the line.

        Returns its length and the index of the line point it reaches.
        """
        walks = []
        for corner in corners:
            for node in self._grid.near(corner):
                away = meters(corner, self._positions[node])
                if away <= CONNECTED_METERS:
                    walk, index = self._walks[node]
                    walks.append((away + walk, index))
        return min(walks, default=None)
