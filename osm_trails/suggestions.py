"""Suggest where sections could be split, from mapped access points."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .footpaths import Footpaths
from .indexed import IndexedLine
from .line import TrailLine
from .snapshot import Position, incomplete, node_position, read_elements

BESIDE_LINE_METERS = 100


class SuggestionKind(StrEnum):
    """What a suggested access point is."""

    TRAILHEAD = "trailhead"
    PARKING = "parking"


_WALK_LIMIT_METERS = {
    SuggestionKind.TRAILHEAD: 4828,  # 3 miles
    SuggestionKind.PARKING: 805,  # half a mile
}

_CLOSED = frozenset(("private", "customers", "no"))

_Corners = tuple[Position, ...]


@dataclass(frozen=True)
class Suggestion:
    """An access point and where a split for it would fall."""

    id: str
    kind: SuggestionKind
    name: str | None
    pin: Position
    split: Position
    split_meters: float
    """Distance along the line from its southern end."""
    walk_meters: float
    """Straight to the line when beside it, otherwise along footpaths."""
    by_footpath: bool
    access_not_stated: bool
    """Parking that doesn't say who may use it."""


def _kind(tags: Mapping[str, str]) -> SuggestionKind | None:
    if tags.get("highway") == "trailhead":
        return SuggestionKind.TRAILHEAD
    if tags.get("amenity") == "parking":
        if tags.get("access") in _CLOSED:
            return None
        return SuggestionKind.PARKING
    return None


def _middle(corners: tuple[Position, ...]) -> Position:
    longitudes, latitudes = zip(*set(corners), strict=True)
    return (
        sum(longitudes) / len(longitudes),
        sum(latitudes) / len(latitudes),
    )


def _places(
    nodes: Mapping[int, Any], ways: Mapping[int, Any]
) -> Iterator[tuple[str, SuggestionKind, Mapping[str, str], _Corners]]:
    """Each trailhead and open parking lot, as a point or an outline."""
    for element in (*nodes.values(), *ways.values()):
        tags = element.get("tags", {})
        kind = _kind(tags)
        if kind is None:
            continue
        ids = element["nodes"] if element["type"] == "way" else [element["id"]]
        corners = tuple(node_position(nodes[node]) for node in ids)
        yield f"{element['type']}/{element['id']}", kind, tags, corners


def _suggest(
    trail: IndexedLine,
    footpaths: Footpaths,
    identity: str,
    kind: SuggestionKind,
    tags: Mapping[str, str],
    corners: _Corners,
) -> Suggestion | None:
    """A suggestion for one place, if it can be reached from the line."""
    near = [
        found
        for corner in corners
        for found in trail.within(corner, BESIDE_LINE_METERS)
    ]
    by_footpath = not near
    if near:
        closest = min(near, key=lambda found: found.away)
        away, split, along = closest.away, closest.point, closest.along
    else:
        walked = footpaths.walk_from(corners)
        if walked is None or walked[0] > _WALK_LIMIT_METERS[kind]:
            return None
        away, index = walked
        split, along = trail.coordinates[index], trail.distances[index]
    return Suggestion(
        identity,
        kind,
        tags.get("name"),
        corners[0] if len(corners) == 1 else _middle(corners),
        split,
        along,
        away,
        by_footpath,
        kind == SuggestionKind.PARKING and "access" not in tags,
    )


def suggest_splits(
    data: Mapping[str, Any], line: TrailLine
) -> tuple[Suggestion, ...]:
    """Suggest splits from the access points in an Overpass response.

    ``line`` is what ``build_line`` returned for the same response.
    Suggestions are ordered from south to north.
    """
    try:
        nodes, ways = read_elements(data)
        trail = IndexedLine(line.coordinates)
        footpaths = Footpaths(nodes, ways, line.coordinates)
        found = [
            suggestion
            for place in _places(nodes, ways)
            if (suggestion := _suggest(trail, footpaths, *place))
        ]
    except (KeyError, TypeError):
        raise incomplete() from None
    return tuple(sorted(found, key=lambda one: (one.split_meters, one.id)))
