"""Read an Overpass API response."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Any

Position = tuple[float, float]
"""Longitude and latitude."""


class TrailErrorCode(StrEnum):
    """Why no trail can be built from a response."""

    TRAIL_INCOMPLETE_DATA = "TRAIL_INCOMPLETE_DATA"
    TRAIL_RELATION_MISSING = "TRAIL_RELATION_MISSING"
    TRAIL_NO_LINE = "TRAIL_NO_LINE"


_MESSAGES = {
    TrailErrorCode.TRAIL_INCOMPLETE_DATA: (
        "The Overpass response is incomplete or invalid"
    ),
    TrailErrorCode.TRAIL_RELATION_MISSING: (
        "The Overpass response doesn't hold the relation"
    ),
    TrailErrorCode.TRAIL_NO_LINE: "The relation has no line with two ends",
}


class TrailDataError(ValueError):
    """A response that no trail can be built from."""

    def __init__(self, code: TrailErrorCode):
        """Store the code and describe it."""
        super().__init__(f"{_MESSAGES[code]} ({code.value})")
        self.code = code


@dataclass(frozen=True)
class Snapshot:
    """The relation's ways in member order, and where their nodes are."""

    data_date: str
    ways: tuple[tuple[int, ...], ...]
    positions: Mapping[int, Position]


def incomplete() -> TrailDataError:
    return TrailDataError(TrailErrorCode.TRAIL_INCOMPLETE_DATA)


def node_position(node: Mapping[str, Any]) -> Position:
    longitude, latitude = node["lon"], node["lat"]
    if not (
        isfinite(longitude)
        and isfinite(latitude)
        and abs(longitude) <= 180
        and abs(latitude) <= 90
    ):
        raise incomplete()
    return (longitude, latitude)


def _member_ways(
    relations: Mapping[int, Any], relation: int, visited: set[int]
) -> Iterator[int]:
    """Way IDs in member order, following child relations."""
    visited.add(relation)
    for member in relations[relation]["members"]:
        if member["type"] == "way":
            yield member["ref"]
        elif member["type"] == "relation" and member["ref"] not in visited:
            yield from _member_ways(relations, member["ref"], visited)


def read_snapshot(data: Mapping[str, Any], relation: int) -> Snapshot:
    """Collect the ways of one relation, refusing a partial response."""
    # Overpass reports a query it couldn't finish in "remark".
    if "remark" in data:
        raise incomplete()
    try:
        elements: dict[str, dict[int, Any]] = {
            "node": {},
            "way": {},
            "relation": {},
        }
        for element in data["elements"]:
            # A node can appear twice, once with tags and once without.
            elements[element["type"]].setdefault(element["id"], element)
        if relation not in elements["relation"]:
            raise TrailDataError(TrailErrorCode.TRAIL_RELATION_MISSING)
        ways = tuple(
            tuple(elements["way"][way]["nodes"])
            for way in _member_ways(elements["relation"], relation, set())
        )
        positions = {
            node: node_position(elements["node"][node])
            for way in ways
            for node in way
        }
        data_date = data["osm3s"]["timestamp_osm_base"]
    except (KeyError, TypeError):
        raise incomplete() from None
    return Snapshot(data_date, ways, positions)


def read_elements(
    data: Mapping[str, Any],
) -> tuple[dict[int, Any], dict[int, Any]]:
    """Every node and way, keeping the copy of each that has tags."""
    elements: dict[str, dict[int, Any]] = {"node": {}, "way": {}}
    for element in data["elements"]:
        kept = elements.get(element["type"])
        if kept is None:
            continue
        if element["id"] not in kept or "tags" in element:
            kept[element["id"]] = element
    return elements["node"], elements["way"]
