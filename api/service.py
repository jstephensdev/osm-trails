"""Check a request body and answer it with the library."""

import json
from collections.abc import Mapping
from dataclasses import asdict
from typing import Any

from osm_trails import (
    Direction,
    TrailDataError,
    build_trail,
    overpass_query,
)


class RequestError(ValueError):
    """A request that can't be answered as it was sent."""


def parse(raw: bytes | bytearray) -> Any:
    """Read a request body."""
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        raise RequestError("the body isn't valid JSON") from None


def write_query(body: Any) -> dict[str, Any]:
    """Answer POST /query."""
    return {"query": overpass_query(_relation(body, {"relation"}))}


def build(body: Any) -> dict[str, Any]:
    """Answer POST /build."""
    relation = _relation(
        body, {"relation", "response", "direction", "other_ways"}
    )
    response = body.get("response")
    if not isinstance(response, dict):
        raise RequestError("response must be a JSON object")
    direction = body.get("direction", Direction.SOUTH_TO_NORTH)
    if direction not in list(Direction):
        choices = ", ".join(Direction)
        raise RequestError(f"direction must be one of {choices}")
    other_ways = body.get("other_ways", [])
    if not isinstance(other_ways, list) or not all(
        isinstance(branch, str) for branch in other_ways
    ):
        raise RequestError("other_ways must be a list of branch IDs as text")
    try:
        trail = build_trail(response, relation, other_ways, direction)
    except TrailDataError:
        raise
    except ValueError as error:
        # The library names the branch IDs it doesn't know.
        raise RequestError(str(error)) from None
    line = trail.line
    return {
        "name": _name(response, relation),
        "data_date": line.data_date,
        "coordinates": line.coordinates,
        "gaps": [
            {"edge": gap.edge, "meters": gap.meters, "blocking": gap.blocking}
            for gap in line.gaps
        ],
        "branches": [asdict(branch) for branch in line.branches],
        "left_out": [asdict(piece) for piece in line.left_out],
        "splits": [asdict(split) for split in trail.splits],
    }


def _relation(body: Any, fields: set[str]) -> int:
    """The relation ID of a body that holds nothing but these fields."""
    if not isinstance(body, dict):
        raise RequestError("the body must be a JSON object")
    unknown = body.keys() - fields
    if unknown:
        raise RequestError(f"unknown field: {', '.join(sorted(unknown))}")
    relation = body.get("relation")
    # True and False are integers in Python.
    if type(relation) is not int or relation <= 0:
        raise RequestError("relation must be a positive whole number")
    return relation


def _name(response: Mapping[str, Any], relation: int) -> str | None:
    """The relation's name in a response that a trail was built from."""
    for element in response["elements"]:
        if element["type"] == "relation" and element["id"] == relation:
            tags = element.get("tags")
            name = tags.get("name") if isinstance(tags, dict) else None
            if isinstance(name, str) and name.strip():
                return name
    return None
