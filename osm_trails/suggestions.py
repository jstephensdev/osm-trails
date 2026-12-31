"""Suggest where sections could be split, from mapped access points."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .footpaths import Footpaths
from .indexed import IndexedLine
from .line import TrailLine
from .snapshot import (
    Position,
    Response,
    incomplete,
    node_positions,
    read_response,
)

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
    """Distance along the line from its start."""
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
    response: Response,
) -> Iterator[tuple[str, SuggestionKind, Mapping[str, str], _Corners]]:
    """Each trailhead and open parking lot, as a point or an outline."""
    for number, node in response.nodes.items():
        kind = _kind(node.tags)
        if kind is not None:
            yield f"node/{number}", kind, node.tags, (node.position,)
    for number, way in response.ways.items():
        kind = _kind(way.tags)
        if kind is None:
            continue
        if not way.nodes:
            raise incomplete()
        corners = node_positions(response.nodes, way.nodes)
        yield f"way/{number}", kind, way.tags, corners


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
    Suggestions are in order along the line.
    """
    return splits_from(read_response(data), line)


def splits_from(response: Response, line: TrailLine) -> tuple[Suggestion, ...]:
    """As ``suggest_splits``, for a response that has been checked."""
    trail = IndexedLine(line.coordinates)
    footpaths = Footpaths(response.nodes, response.ways, line.coordinates)
    found = [
        suggestion
        for place in _places(response)
        if (suggestion := _suggest(trail, footpaths, *place))
    ]
    return tuple(sorted(found, key=lambda one: (one.split_meters, one.id)))
