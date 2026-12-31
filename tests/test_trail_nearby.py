"""Searching for what is near a position, and the memory it takes."""

import tracemalloc
from random import Random

from trail_snapshots import RELATION, position, snapshot

from osm_trails import build_trail
from osm_trails.indexed import IndexedLine


def test_a_long_segment_takes_little_memory():
    # One segment about half a degree east and half a degree north.
    data = snapshot({1: (0, 0), 2: (500, 500)}, {100: [1, 2]})

    tracemalloc.start()
    try:
        build_trail(data, RELATION)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 1_000_000


def test_a_search_finds_a_long_edge_far_from_its_ends():
    # One edge about 5 km east and 5 km north.
    line = IndexedLine((position(0, 0), position(50, 50)))

    (found,) = line.within(position(25, 25), 100)

    assert found.away < 1


def test_a_search_finds_what_checking_every_edge_finds():
    random = Random(1)

    def somewhere():
        return position(random.uniform(0, 3), random.uniform(0, 3))

    # Random corners make short and long edges that cross each other.
    line = IndexedLine(tuple(somewhere() for _ in range(300)))
    every_edge = range(len(line.coordinates) - 1)

    for _ in range(200):
        target = somewhere()

        assert list(line.within(target, 100)) == list(
            line.on_edges(target, 100, every_edge)
        )
