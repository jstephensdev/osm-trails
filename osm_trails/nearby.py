"""Find what is near a position without checking everything."""

from collections import defaultdict
from collections.abc import Iterator
from math import cos, floor, radians

from .snapshot import Position

_CELL_METERS = 200
"""Larger than any search distance, so neighboring cells are enough."""

_DEGREE_METERS = 111_195

_CELL_LIMIT = 16
"""An item covering more cells than this isn't filed in them."""


class Grid[T]:
    """Items filed by the cells of the ground they cover.

    An item that covers many cells goes on one list that every search
    checks. Memory then depends on how many items there are, not on how
    much ground they cover.
    """

    def __init__(self, latitude: float):
        """Size cells for positions near this latitude."""
        self._height = _CELL_METERS / _DEGREE_METERS
        self._width = self._height / max(cos(radians(latitude)), 0.01)
        self._cells: dict[tuple[int, int], list[T]] = defaultdict(list)
        self._wide: list[T] = []

    def _cell(self, position: Position) -> tuple[int, int]:
        return (
            floor(position[0] / self._width),
            floor(position[1] / self._height),
        )

    def add(self, item: T, *corners: Position) -> None:
        """File an item in every cell of the box around its corners."""
        columns, rows = zip(*map(self._cell, corners), strict=True)
        across = max(columns) - min(columns) + 1
        down = max(rows) - min(rows) + 1
        if across * down > _CELL_LIMIT:
            self._wide.append(item)
            return
        for column in range(min(columns), max(columns) + 1):
            for row in range(min(rows), max(rows) + 1):
                self._cells[column, row].append(item)

    def near(self, position: Position) -> Iterator[T]:
        """Items that may be near, maybe repeated.

        These are all the wide items, and those in this cell and the ones
        around it.
        """
        yield from self._wide
        column, row = self._cell(position)
        for x in (column - 1, column, column + 1):
            for y in (row - 1, row, row + 1):
                yield from self._cells.get((x, y), ())
