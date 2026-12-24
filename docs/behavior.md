# Behavior and interface

`build_trail(data, relation, other_ways=())` takes a parsed Overpass API JSON response and a relation ID. It returns a `Trail`:

| Member | Contents |
| --- | --- |
| `line` | The `TrailLine` that `build_line` returns |
| `splits` | The `Suggestion` values that `suggest_splits` returns |
| `coordinates` | The line's coordinates |
| `length_meters` | The line's length, including straight joins over gaps |
| `to_geojson()` | A GeoJSON `FeatureCollection` |

Each GeoJSON feature has a `kind` property: `trail`, `gap`, `branch` (the way not taken), `left_out`, `trailhead` or `parking`.

`overpass_query(relation)` returns a query for a suitable response. It follows child relations one level down.

## The line

`build_line(data, relation, other_ways=())` builds the line alone.

The response must hold the relation, any child relations, their ways and those ways' nodes, and `osm3s.timestamp_osm_base`.

It returns a `TrailLine`:

| Field | Contents |
| --- | --- |
| `data_date` | The date of the map data |
| `coordinates` | Longitude and latitude pairs, from south to north |
| `gaps` | Straight joins: the index of the edge, its length in meters and whether it blocks (over 100 m) |
| `branches` | Places with two ways: an ID, both ways with the shorter first, and whether the other is chosen |
| `left_out` | Dead ends and loose pieces: the southern point and the length in meters |

`other_ways` holds branch IDs to take the longer way at. A branch ID stays the same while its two junction nodes do.

It raises `TrailDataError` with a `code`:

| Code | Cause |
| --- | --- |
| `TRAIL_INCOMPLETE_DATA` | Overpass reported a problem, or a relation, way, node or date is missing or invalid |
| `TRAIL_RELATION_MISSING` | The response doesn't hold the relation |
| `TRAIL_NO_LINE` | No piece of the network has two dead ends |

## Rules

- Ways join where they share a node. Roles are ignored.
- In each joined piece, the line is the shortest route between the two dead ends farthest apart. It passes no node twice, so a way listed twice is walked once. Routes of equal length follow member order.
- The line starts with the longest piece. Another piece continues it when one of its ends faces an end of the line and it is longer than the space between them. The space is a gap. Every other piece is left out.
- A second route between two nodes of the line is a branch. Where several second routes overlap and no single one spans them, none is offered and they are left out.

## Suggestions

`suggest_splits(data, line)` takes the same response and the `TrailLine` built from it. It reads `highway=trailhead` and `amenity=parking` nodes and ways, and footpath ways. It returns `Suggestion` values from south to north:

| Field | Contents |
| --- | --- |
| `id` | The OpenStreetMap element, such as `node/3` |
| `kind` | `trailhead` or `parking` |
| `name` | The mapped name, or none |
| `pin` | The place itself; the middle of a mapped outline |
| `split`, `split_meters` | Where the split would fall, and its distance along the line |
| `walk_meters`, `by_footpath` | The straight distance when beside the line, otherwise the distance along footpaths |
| `access_not_stated` | Parking with no `access` tag |

- A place within 100 m of the line splits at the nearest point.
- Otherwise a footpath must connect it: up to 4,828 m for a trailhead and 805 m for parking. The split falls where the footpath meets the line.
- Footpaths are `highway` `path`, `footway`, `steps`, `track`, `bridleway`, `pedestrian` or `service`. They join where they share a node. A place within 30 m of a footpath node is connected to it.
- Parking tagged `access` `private`, `customers` or `no` is left out.
- A missing node raises `TRAIL_INCOMPLETE_DATA`.

## Matching another line

`LineMatcher(coordinates)` takes a new line.

`point(coordinate, near_meters)` places a saved point. It returns the `position`, `coordinate` and distance `meters` on the new line, or none if the line isn't within 25 m. `near_meters`, the distance along the old line, picks between places where the new line passes more than once.

`stretch(old, start, end)` takes the old line and two `LinePosition` values, each an `edge` and a `fraction`. It returns the new start and end, in the same order as given, or none.

- The old stretch is checked every 10 m or less. All of it must be within 25 m of the new line, in order.
- The matched part of the new line must also stay within 25 m of the old stretch, so a new detour doesn't count as a match.
- The new line may run in either direction.
- A stretch that could be in more than one place, such as ground walked twice, returns none.

## Limits

- A dead end that reaches farther than the trail's real end would be taken as the end.
- A closed loop that the trail walks in full isn't followed all the way around.
- A footpath connects to a place only near one of its nodes, so a long straight segment passing a lot can be missed.
- Barriers and one-way or closed footpaths aren't considered.
- Matching is by position only. A new path less than 25 m from the old one counts as the same.
