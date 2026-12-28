"""Turn an OpenStreetMap route relation into one continuous trail line."""

from .direction import Direction
from .line import Branch, Gap, LeftOut, TrailLine, build_line
from .matching import LineMatcher, LinePosition, Placement
from .query import overpass_query
from .snapshot import Position, TrailDataError, TrailErrorCode
from .suggestions import Suggestion, SuggestionKind, suggest_splits
from .trail import Trail, build_trail

__all__ = [
    "Branch",
    "Direction",
    "Gap",
    "LeftOut",
    "LineMatcher",
    "LinePosition",
    "Placement",
    "Position",
    "Suggestion",
    "SuggestionKind",
    "Trail",
    "TrailDataError",
    "TrailErrorCode",
    "TrailLine",
    "build_line",
    "build_trail",
    "overpass_query",
    "suggest_splits",
]
