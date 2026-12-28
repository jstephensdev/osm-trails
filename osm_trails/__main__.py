"""The ``osm-trails`` command."""

import argparse
import json
import sys
from collections.abc import Sequence

from .direction import Direction
from .query import overpass_query
from .snapshot import TrailDataError
from .trail import Trail, build_trail


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="osm-trails",
        description="Turn an OpenStreetMap route relation into a trail line.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    query = commands.add_parser("query", help="print the Overpass query")
    query.add_argument("relation", type=int, help="route relation ID")
    build = commands.add_parser("build", help="write the trail as GeoJSON")
    build.add_argument("relation", type=int, help="route relation ID")
    build.add_argument(
        "response",
        nargs="?",
        default="-",
        help="saved Overpass response (default: standard input)",
    )
    build.add_argument(
        "--other-way",
        action="append",
        default=[],
        metavar="BRANCH",
        help="take the longer way at this branch ID; can be repeated",
    )
    build.add_argument(
        "--direction",
        choices=[direction.value for direction in Direction],
        default=Direction.SOUTH_TO_NORTH.value,
        help="which way the line runs (default: %(default)s)",
    )
    return parser


def _summary(trail: Trail) -> str:
    line = trail.line
    return (
        f"{trail.length_meters / 1000:.1f} km, gaps: {len(line.gaps)}, "
        f"branches: {len(line.branches)}, left out: {len(line.left_out)}, "
        f"suggested splits: {len(trail.splits)}"
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command and return its exit status."""
    options = _parser().parse_args(arguments)
    if options.command == "query":
        print(overpass_query(options.relation), end="")
        return 0
    try:
        if options.response == "-":
            data = json.load(sys.stdin)
        else:
            with open(options.response, encoding="utf-8") as file:
                data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("the response is not a JSON object")
        trail = build_trail(
            data, options.relation, options.other_way, options.direction
        )
    except TrailDataError as error:
        print(f"osm-trails: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"osm-trails: can't read the response: {error}", file=sys.stderr)
        return 1
    json.dump(trail.to_geojson(), sys.stdout)
    print()
    print(_summary(trail), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
