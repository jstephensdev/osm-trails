"""Check an Overpass API response and read it.

Everything the library uses is checked here, once. The rest of the library
relies on it.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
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
class Node:
    position: Position
    tags: Mapping[str, str]


@dataclass(frozen=True)
class Way:
    nodes: tuple[int, ...]
    tags: Mapping[str, str]


@dataclass(frozen=True)
class Member:
    kind: str
    ref: int


@dataclass(frozen=True)
class Response:
    """A checked response, with its elements by ID."""

    data_date: str
    nodes: Mapping[int, Node]
    ways: Mapping[int, Way]
    relations: Mapping[int, tuple[Member, ...]]


@dataclass(frozen=True)
class Snapshot:
    """The relation's ways in member order, and where their nodes are."""

    data_date: str
    ways: tuple[tuple[int, ...], ...]
    positions: Mapping[int, Position]


def incomplete() -> TrailDataError:
    return TrailDataError(TrailErrorCode.TRAIL_INCOMPLETE_DATA)


def _object(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise incomplete()
    return value


def _list(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise incomplete()
    return value


def _text(value: Any) -> str:
    if not isinstance(value, str):
        raise incomplete()
    return value


def _id(value: Any) -> int:
    # True and False are integers in Python, so check the exact type.
    if type(value) is not int:
        raise incomplete()
    return value


def _degrees(value: Any, limit: int) -> float:
    # The range also refuses infinity and "not a number".
    if type(value) not in (int, float) or not -limit <= value <= limit:
        raise incomplete()
    return value


def _tags(element: Mapping[str, Any]) -> Mapping[str, str]:
    tags = _object(element.get("tags", {}))
    for value in tags.values():
        _text(value)
    return tags


def _node(element: Mapping[str, Any]) -> Node:
    position = (
        _degrees(element.get("lon"), 180),
        _degrees(element.get("lat"), 90),
    )
    return Node(position, _tags(element))


def _way(element: Mapping[str, Any]) -> Way:
    nodes = tuple(_id(node) for node in _list(element.get("nodes")))
    return Way(nodes, _tags(element))


def _member(value: Any) -> Member:
    member = _object(value)
    return Member(_text(member.get("type")), _id(member.get("ref")))


def read_response(data: Mapping[str, Any]) -> Response:
    """Check a whole response, refusing a partial or invalid one."""
    # Overpass reports a query it couldn't finish in "remark".
    if "remark" in _object(data):
        raise incomplete()
    nodes: dict[int, Node] = {}
    ways: dict[int, Way] = {}
    relations: dict[int, tuple[Member, ...]] = {}
    for value in _list(data.get("elements")):
        element = _object(value)
        kind = _text(element.get("type"))
        number = _id(element.get("id"))
        # A node or way can appear twice. The copy with tags is kept.
        if kind == "node":
            node = _node(element)
            if number not in nodes or node.tags:
                nodes[number] = node
        elif kind == "way":
            way = _way(element)
            if number not in ways or way.tags:
                ways[number] = way
        elif kind == "relation":
            members = _list(element.get("members"))
            relations.setdefault(number, tuple(map(_member, members)))
        else:
            raise incomplete()
    data_date = _text(_object(data.get("osm3s")).get("timestamp_osm_base"))
    return Response(data_date, nodes, ways, relations)


def node_positions(
    nodes: Mapping[int, Node], ids: Iterable[int]
) -> tuple[Position, ...]:
    """Where these nodes are, refusing a response that lacks one."""
    try:
        return tuple(nodes[number].position for number in ids)
    except KeyError:
        raise incomplete() from None


def _member_ways(
    relations: Mapping[int, tuple[Member, ...]], relation: int
) -> Iterator[int]:
    """Way IDs in member order, following child relations."""
    visited = {relation}
    # A stack rather than recursion, so relations can nest to any depth.
    waiting = [iter(relations[relation])]
    while waiting:
        member = next(waiting[-1], None)
        if member is None:
            waiting.pop()
        elif member.kind == "way":
            yield member.ref
        elif member.kind == "relation" and member.ref not in visited:
            visited.add(member.ref)
            if member.ref not in relations:
                raise incomplete()
            waiting.append(iter(relations[member.ref]))


def read_snapshot(response: Response, relation: int) -> Snapshot:
    """Collect the ways of one relation."""
    if relation not in response.relations:
        raise TrailDataError(TrailErrorCode.TRAIL_RELATION_MISSING)
    ways = []
    positions: dict[int, Position] = {}
    for number in _member_ways(response.relations, relation):
        if number not in response.ways:
            raise incomplete()
        nodes = response.ways[number].nodes
        ways.append(nodes)
        positions.update(
            zip(nodes, node_positions(response.nodes, nodes), strict=True)
        )
    return Snapshot(response.data_date, tuple(ways), positions)
