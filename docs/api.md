# HTTP API

The API lets a program that isn't written in Python use osm-trails. It answers with JSON, makes no network requests and stores nothing. The caller downloads the map data.

It isn't part of the installed Python package. [Run the image](../README.md#use-it-over-http) to start it.

| Request | Purpose |
| --- | --- |
| [`POST /query`](#post-query) | Write the Overpass query for a relation |
| [`POST /build`](#post-build) | Build a trail from the Overpass response |
| [`GET /health`](#get-health) | Say that the API is ready, and its version |

To build a trail, send the relation ID to `/query`, send the query to an Overpass server, then send its response to `/build`. Keep the response and reuse it.

## POST /query

```json
{"relation": 1}
```

`relation` is the relation's ID, a positive whole number. The answer holds the query as text, shortened here:

```json
{"query": "[out:json][timeout:300][maxsize:536870912];\nrel(1)->.top;\n..."}
```

## POST /build

| Field | Contents |
| --- | --- |
| `relation` | The relation's ID, a positive whole number |
| `response` | The Overpass response, as a JSON object rather than as text |
| `direction` | Optional. `south_to_north` (the default), `north_to_south`, `east_to_west` or `west_to_east` |
| `other_ways` | Optional. A list of branch IDs to take the longer way at. The default is an empty list |

```json
{
  "relation": 1,
  "response": {"osm3s": {"timestamp_osm_base": "2026-01-02T03:04:05Z"}, "elements": []},
  "direction": "south_to_north",
  "other_ways": []
}
```

The `elements` are left out above. To send the made-up trail in this repository, from its root:

```sh
{ printf '{"relation": 1, "response": '; cat examples/response.json; printf '}'; } |
  curl --data-binary @- http://127.0.0.1:8000/build
```

The answer, laid out for reading:

```json
{
  "name": "Example Trail",
  "data_date": "2026-01-02T03:04:05Z",
  "coordinates": [
    [20.0, 10.0], [20.0, 10.005], [20.0, 10.01], [20.0, 10.015],
    [20.0, 10.0155], [20.0, 10.02], [20.0, 10.025]
  ],
  "gaps": [
    {"edge": 3, "meters": 55.59754011662153, "blocking": false}
  ],
  "branches": [
    {
      "id": "2-3",
      "ways": [
        [[20.0, 10.005], [20.0, 10.01]],
        [[20.0, 10.005], [20.002, 10.0075], [20.0, 10.01]]
      ],
      "other_chosen": false
    }
  ],
  "left_out": [
    {"position": [20.0, 10.005], "meters": 219.00818336183985}
  ],
  "splits": [
    {
      "id": "node/11",
      "kind": "trailhead",
      "name": "South Gate",
      "pin": [20.0005, 10.0],
      "split": [20.0, 10.0],
      "split_meters": 0.0,
      "walk_meters": 54.75288855526602,
      "by_footpath": false,
      "access_not_stated": false
    },
    {
      "id": "node/9",
      "kind": "parking",
      "name": "Example Lot",
      "pin": [20.004, 10.02],
      "split": [20.0, 10.02],
      "split_meters": 2223.9016046706965,
      "walk_meters": 437.9961215523485,
      "by_footpath": true,
      "access_not_stated": false
    }
  ]
}
```

- `name` is the relation's `name` tag, or `null` if it has none.
- Names come from public map data that anyone can edit. Escape them before you show them in a web page.
- Every position is a longitude and a latitude. Distances are in meters and aren't rounded.
- A gap runs from `coordinates[edge]` to `coordinates[edge + 1]`. `blocking` is true when it is over 100 m.
- `ways` lists the shorter way first.
- The other fields are those of [the line](behavior.md#the-line) and its [suggestions](behavior.md#suggestions).

The data is © OpenStreetMap contributors. Credit them when you publish a trail built from it.

## GET /health

```json
{"status": "ok", "version": "0.4.0"}
```

`version` is the osm-trails version. The API answers this during a build.

## Errors

An error has a `code` for programs and a `message` for people:

```json
{"code": "BAD_REQUEST", "message": "relation must be a positive whole number"}
```

| Status | Code | Cause |
| --- | --- | --- |
| 400 | `BAD_REQUEST` | The body isn't valid JSON, a field is missing, invalid or unknown, or a branch ID matches no branch |
| 403 | `FORBIDDEN_ORIGIN` | A `POST` has an `Origin` header, which a browser adds to requests from a web page |
| 404 | `NOT_FOUND` | No such path |
| 405 | `METHOD_NOT_ALLOWED` | The path takes another method, which the `Allow` header names |
| 408 | `BODY_TIMEOUT` | The body took over 60 seconds to arrive |
| 411 | `LENGTH_REQUIRED` | The request has no `Content-Length`, or its body is chunked |
| 413 | `BODY_TOO_LARGE` | The body is over 51 MiB for `/build`, or 64 KiB for `/query` |
| 422 | `TRAIL_INCOMPLETE_DATA`, `TRAIL_RELATION_MISSING` or `TRAIL_NO_LINE` | No trail can be built from the response. [The line](behavior.md#the-line) explains each code |
| 500 | `INTERNAL_ERROR` | Something unexpected. The details are in the container's log |

## Limits

- **One build at a time.** Other builds wait, and the API reads a waiting request's body only when its turn comes. Allow for the wait in the caller's timeout.
- **Slow builds.** A build has no time limit. A response with very many dead ends, loose pieces or segments several kilometers long can take a very long time, and other builds wait until it finishes or the container is stopped.
- **Memory.** Give the container 1 GB. A body made to use as much memory as possible could need more, and Docker would then stop the container.
- **Private use.** There is no sign-in, HTTPS or rate limit. A `POST` from a web page is refused, but anything else that can reach the API can use it. Keep it on a private network and call it from your own server.
