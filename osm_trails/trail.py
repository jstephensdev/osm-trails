"""Build a trail in one call and write it as GeoJSON."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from .direction import Direction
from .graph import meters
from .line import TrailLine, line_from
from .snapshot import Position, read_response
from .suggestions import Suggestion, splits_from


def _feature(
    geometry: str, coordinates: Any, **properties: Any
) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": geometry, "coordinates": coordinates},
        "properties": properties,
    }


@dataclass(frozen=True)
class Trail:
    """A trail line and the places it could be split into sections."""

    line: TrailLine
    splits: tuple[Suggestion, ...]

    @property
    def coordinates(self) -> tuple[Position, ...]:
        """Longitude and latitude pairs, in the line's direction."""
        return self.line.coordinates

    @property
    def length_meters(self) -> float:
        """The length of the line, including straight joins over gaps."""
        return sum(
            meters(start, end) for start, end in pairwise(self.coordinates)
        )

    def to_geojson(self) -> dict[str, Any]:
        """A FeatureCollection. Each feature's ``kind`` says what it is."""
        line = self.line
        features = [
            _feature(
                "LineString",
                [list(point) for point in line.coordinates],
                kind="trail",
                direction=Direction(line.direction).value,
                length_meters=round(self.length_meters, 1),
                data_date=line.data_date,
                attribution="© OpenStreetMap contributors",
            )
        ]
        for gap in line.gaps:
            ends = line.coordinates[gap.edge : gap.edge + 2]
            features.append(
                _feature(
                    "LineString",
                    [list(point) for point in ends],
                    kind="gap",
                    meters=round(gap.meters, 1),
                    blocking=gap.blocking,
                )
            )
        for branch in line.branches:
            # The way the line doesn't take.
            unused = branch.ways[0 if branch.other_chosen else 1]
            features.append(
                _feature(
                    "LineString",
                    [list(point) for point in unused],
                    kind="branch",
                    id=branch.id,
                )
            )
        for piece in line.left_out:
            features.append(
                _feature(
                    "Point",
                    list(piece.position),
                    kind="left_out",
                    meters=round(piece.meters, 1),
                )
            )
        for split in self.splits:
            features.append(
                _feature(
                    "Point",
                    list(split.pin),
                    kind=split.kind.value,
                    id=split.id,
                    name=split.name,
                    split=list(split.split),
                    split_meters=round(split.split_meters, 1),
                    walk_meters=round(split.walk_meters, 1),
                    by_footpath=split.by_footpath,
                    access_not_stated=split.access_not_stated,
                )
            )
        return {"type": "FeatureCollection", "features": features}


def build_trail(
    data: Mapping[str, Any],
    relation: int,
    other_ways: Collection[str] = (),
    direction: Direction | str = Direction.SOUTH_TO_NORTH,
) -> Trail:
    """Build a trail from a parsed Overpass response.

    ``other_ways`` holds the IDs of branches to take the longer way at.
    ``direction`` chooses which end the line starts from.
    Raise TrailDataError if the response can't make a trail.
    """
    direction = Direction(direction)
    response = read_response(data)
    line = line_from(response, relation, other_ways, direction)
    return Trail(line, splits_from(response, line))
