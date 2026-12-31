# osm-trails: design

Why osm-trails is built the way it is. See the [README](README.md) for what it is, [CONTRIBUTING.md](CONTRIBUTING.md) for how to work on it, and [Behavior and interface](docs/behavior.md) for what it does.

## Goals

- Turn a route relation into **one continuous line**.
- **Report every decision:** gaps, branches and left-out pieces.
- **Refuse rather than guess** when the data can't support an answer.
- Give the **same line whatever order the map data is in**, wherever possible.
- Work from **Python, the command line or HTTP**.

## Non-goals

- Downloading map data or storing anything
- Rules specific to one application
- Sign-in, HTTPS or rate limits in the HTTP API

## Key decisions

| Area | Decision | Why |
|---|---|---|
| Incomplete data | Refused with an error code | A line built from it couldn't be relied on |
| Checking map data | `snapshot.py` checks its values before the rest of the library uses them | Bad values get one clear error, and other files don't each have to check for them |
| Child relations | The query follows them to every level | The reader does too, so a route with sections inside sections would otherwise be refused as incomplete |
| Direction | Judged by the line's two ends, with fixed rules for ties | The order of the map data never decides |
| Branch IDs | Made from the branch's two junction nodes | An ID stays the same while those nodes do, and works in every direction |
| Unknown branch IDs | Refused, naming each one | Ignoring one would silently take the shorter way |
| Finding saved places | Returns nothing when there is no match, or when a section could be in several places | A wrong place is worse than none |
| Matching a section | Checked both ways: old against new, and new against old | A new detour doesn't count as a match |
| HTTP API | In `api/`, outside the installed package, using only the standard library | Programs that aren't written in Python can use osm-trails |
| Web pages | A `POST` with an `Origin` header is refused | A page could otherwise use a visitor's computer to send requests to a private API |
| Slow builds | No time limit, and the risk is documented | Stopping a build would need a separate process for each one, and the API is for private use |
| API memory | 1 GB for the container | A response near the size limit needs several hundred MiB |
| Checks | Each run builds the image and uses a temporary container | Checks can't run old code, and a rebuild can't change the code being tested |
| Install test | Gets only the files the package needs | It downloads build tools, so it shouldn't see the rest of the project |
| Development tools | Docker is the only documented way to run them | One list of commands to keep correct |

## Architecture

- **`osm_trails/`** is the library and command. It takes map data that the caller has already downloaded.
- **`api/`** passes HTTP requests to the library and follows the same rules.
- **Nearby searches** use a grid whose cells are larger than any search distance, so only neighboring cells need checking. An edge covering more than 16 cells goes on one list that every search checks, so memory depends on how much data there is, not on how much ground it covers.
