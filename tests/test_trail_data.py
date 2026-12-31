"""What the one check of a response refuses."""

from collections.abc import Callable
from typing import Any

import pytest
from trail_snapshots import RELATION, position, snapshot

from osm_trails import TrailDataError, build_line, build_trail


def trail_data() -> dict[str, Any]:
    """A straight trail with a named trailhead on it."""
    data = snapshot({1: (0, 0), 2: (0, 5)}, {100: [1, 2]})
    longitude, latitude = position(0, 0)
    data["elements"].append(
        {
            "type": "node",
            "id": 3,
            "lon": longitude,
            "lat": latitude,
            "tags": {"highway": "trailhead", "name": "Made-up Gate"},
        }
    )
    return data


def element(data: dict[str, Any], kind: str) -> dict[str, Any]:
    return next(one for one in data["elements"] if one["type"] == kind)


def changed(kind: str, key: str, value: Any) -> Callable[[dict], None]:
    """A change to the first element of one kind."""
    return lambda data: element(data, kind).update({key: value})


def member(key: str, value: Any) -> Callable[[dict], None]:
    return lambda data: element(data, "relation")["members"][0].update(
        {key: value}
    )


DAMAGE = {
    "elements not a list": lambda data: data.update(elements={}),
    "element not an object": lambda data: data["elements"].append("node"),
    "type not text": changed("node", "type", ["node"]),
    "unknown type": changed("node", "type", "area"),
    "ID as text": changed("way", "id", "100"),
    "ID as a fraction": changed("node", "id", 1.5),
    "ID as true": changed("node", "id", True),
    "longitude as text": changed("node", "lon", "20"),
    "latitude as true": changed("node", "lat", True),
    "latitude huge": changed("node", "lat", 10**400),
    "latitude not a number": changed("node", "lat", float("nan")),
    "longitude out of range": changed("node", "lon", 181),
    "way nodes not a list": changed("way", "nodes", "12"),
    "way node not a number": changed("way", "nodes", [1, "2"]),
    "members not a list": changed("relation", "members", {}),
    "member not an object": changed("relation", "members", ["way"]),
    "member type not text": member("type", None),
    "member ref not a number": member("ref", "100"),
    "tags not an object": changed("node", "tags", ["highway"]),
    "tag not text": changed(
        "node", "tags", {"highway": "trailhead", "name": 5}
    ),
    "date not text": lambda data: data["osm3s"].update(timestamp_osm_base=1),
}


@pytest.mark.parametrize("damage", DAMAGE.values(), ids=DAMAGE.keys())
@pytest.mark.parametrize("build", [build_line, build_trail])
def test_refuses_a_value_of_the_wrong_kind(build, damage):
    data = trail_data()
    damage(data)

    with pytest.raises(TrailDataError) as refused:
        build(data, RELATION)

    assert refused.value.code == "TRAIL_INCOMPLETE_DATA"


def test_refuses_an_area_with_no_corners():
    data = trail_data()
    data["elements"].append(
        {"type": "way", "id": 500, "nodes": [], "tags": {"amenity": "parking"}}
    )

    with pytest.raises(TrailDataError) as refused:
        build_trail(data, RELATION)

    assert refused.value.code == "TRAIL_INCOMPLETE_DATA"


def test_follows_very_deeply_nested_relations():
    data = trail_data()
    relation = element(data, "relation")
    ways = relation["members"]
    deepest = 3000
    for number in range(RELATION + 1, deepest + 1):
        relation["members"] = [{"type": "relation", "ref": number}]
        relation = {"type": "relation", "id": number, "members": []}
        data["elements"].append(relation)
    relation["members"] = ways

    line = build_line(data, RELATION)

    assert line.coordinates == (position(0, 0), position(0, 5))
