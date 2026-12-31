# Behavior and interface

`build_trail(data, relation, other_ways=(), direction="south_to_north")` takes a parsed Overpass API JSON response and a relation ID. It returns a `Trail`:

| Member | Contents |
| --- | --- |
| `line` | The `TrailLine` that `build_line` returns |
| `splits` | The `Suggestion` values that `suggest_splits` returns |
| `coordinates` | The line's coordinates |
| `length_meters` | The line's length, including straight joins over gaps |
| `to_geojson()` | A GeoJSON `FeatureCollection` |

Each GeoJSON feature has a `kind` property: `trail`, `gap`, `branch` (the way not taken), `left_out`, `trailhead` or `parking`. The `trail` feature also has a `direction` property.

The [HTTP API](api.md) offers `overpass_query` and `build_trail` to programs that aren't written in Python. It follows the rules here.

`overpass_query(relation)` returns a query for a suitable response. It follows child relations to every level.

## The line

`build_line(data, relation, other_ways=(), direction="south_to_north")` builds the line alone.

The response must hold the relation, any child relations, their ways and those ways' nodes, and `osm3s.timestamp_osm_base`.

It returns a `TrailLine`:

| Field | Contents |
| --- | --- |
| `data_date` | The date of the map data |
| `coordinates` | Longitude and latitude pairs, in the line's [direction](#direction) |
| `gaps` | Straight joins: the index of the edge, its length in meters and whether it blocks (over 100 m) |
| `branches` | Places with two ways: an ID, both ways with the shorter first, and whether the other is chosen |
| `left_out` | Dead ends and loose pieces: the southern point and the length in meters, listed from south to north |
| `direction` | The direction the line was built in. A `TrailLine` created without one has `south_to_north` |

`other_ways` holds branch IDs to take the longer way at. A single ID can be given as text, and empty text means none. A branch ID stays the same while its two junction nodes do. If any ID matches no branch, `build_line` raises `ValueError` naming each one that doesn't.

On the command line, an `--other-way` ID that matches no branch exits with status 1 and writes no GeoJSON.

`build_line` raises `TrailDataError` with a `code` when the data is the problem:

| Code | Cause |
| --- | --- |
| `TRAIL_INCOMPLETE_DATA` | Overpass reported a problem, a relation, way, node or date that is needed is missing, or any value in the response is of the wrong kind or out of range |
| `TRAIL_RELATION_MISSING` | The response doesn't hold the relation |
| `TRAIL_NO_LINE` | No piece of the network has two dead ends |

## Direction

`direction` chooses which end the line starts from. It takes a `Direction` or its text value. The default is `south_to_north`. Any other value raises `ValueError`.

On the command line, use `osm-trails build --direction` with one of the same values. Any other value exits with status 2 and writes no GeoJSON.

| Direction | Starts at | If the ends tie, starts at |
| --- | --- | --- |
| `south_to_north` | The southern end | The western end |
| `north_to_south` | The northern end | The eastern end |
| `west_to_east` | The western end | The southern end |
| `east_to_west` | The eastern end | The northern end |

- Only the two ends of the line decide where it starts. In between, a winding trail can head any way.
- South and north compare the latitudes of the ends. West and east compare their longitudes. The ends tie when those are equal, and the order of the map data never decides.
- If both ends are at the same position, `south_to_north` and `west_to_east` start at the end with the lower OpenStreetMap node ID. The other two start at the other end.
- `coordinates`, `gaps`, `branches` and suggested splits follow the direction. A gap's edge counts from the chosen start, and both ways at a branch run in the line's direction.
- A branch ID is the same in every direction, so an ID from one works in another.
- `left_out` doesn't depend on the direction.
- If the ends are nearly level on the chosen axis, a small map change can swap which one the line starts from. Choose the axis the trail mostly follows. When you save distances along the line, save its start point too, so you can tell if it moved.

## Rules

- Ways join where they share a node. Roles are ignored.
- In each joined piece, the line is the shortest route between the two dead ends farthest apart. It passes no node twice, so a way listed twice is walked once. Routes of equal length follow member order.
- The line starts with the longest piece. Another piece continues it when one of its ends faces an end of the line and it is longer than the space between them. The space is a gap. Every other piece is left out.
- A second route between two nodes of the line is a branch. Where several second routes overlap and no single one spans them, none is offered and they are left out.

## Suggestions

`suggest_splits(data, line)` takes the same response and the `TrailLine` built from it. It reads `highway=trailhead` and `amenity=parking` nodes and ways, and footpath ways. It returns `Suggestion` values in order along the line, from its start:

| Field | Contents |
| --- | --- |
| `id` | The OpenStreetMap element, such as `node/3` |
| `kind` | `trailhead` or `parking` |
| `name` | The mapped name, or none |
| `pin` | The place itself; the middle of a mapped outline |
| `split`, `split_meters` | Where the split would fall, and its distance along the line from its start |
| `walk_meters`, `by_footpath` | The straight distance when beside the line, otherwise the distance along footpaths |
| `access_not_stated` | Parking with no `access` tag |

- A place within 100 m of the line splits at the nearest point.
- Otherwise a footpath must connect it: up to 4,828 m for a trailhead and 805 m for parking. The split falls where the footpath meets the line.
- Footpaths are `highway` `path`, `footway`, `steps`, `track`, `bridleway`, `pedestrian` or `service`. They join where they share a node. A place within 30 m of a footpath node is connected to it.
- Parking tagged `access` `private`, `customers` or `no` is left out.
- A missing node raises `TRAIL_INCOMPLETE_DATA`.

## Matching another line

`LineMatcher(coordinates)` takes a new line.

`point(coordinate, near_meters)` places a saved point. It returns the `position`, `coordinate` and distance `meters` on the new line, or none if the line isn't within 25 m. `near_meters`, the distance along the old line, picks between places where the new line passes more than once. Measure it in the new line's direction: if the old line ran the other way, use the old line's length minus the saved distance.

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
- West and east can be swapped on a trail that crosses the 180° meridian.
- When two second ways at a branch, or two places to split, are exactly equal, a line built in the opposite direction can use the other one.
