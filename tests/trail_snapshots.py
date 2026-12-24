"""Made-up Overpass responses. Positions are nowhere near a real trail.

One unit is 0.001 degrees, about 111 m, east or north of (20 E, 10 N).
"""

RELATION = 1
DATA_DATE = "2026-01-02T03:04:05Z"


def position(east: float, north: float) -> tuple[float, float]:
    return (round(20 + east / 1000, 7), round(10 + north / 1000, 7))


def snapshot(
    points: dict[int, tuple[float, float]], ways: dict[int, list[int]]
) -> dict:
    """A response holding one relation of the given ways, in that order."""
    nodes = []
    for node_id, point in points.items():
        longitude, latitude = position(*point)
        nodes.append(
            {"type": "node", "id": node_id, "lon": longitude, "lat": latitude}
        )
    return {
        "osm3s": {"timestamp_osm_base": DATA_DATE},
        "elements": [
            {
                "type": "relation",
                "id": RELATION,
                "members": [
                    {"type": "way", "ref": way_id, "role": ""}
                    for way_id in ways
                ],
            },
            *(
                {"type": "way", "id": way_id, "nodes": node_ids}
                for way_id, node_ids in ways.items()
            ),
            *nodes,
        ],
    }
