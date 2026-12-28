"""Write the Overpass API query that a trail is built from."""

# The relation and its child relations at every level, their ways, then what
# lies within walking reach: parking to 900 m, trailheads and footpaths to
# 4,900 m.
_QUERY = """\
[out:json][timeout:300][maxsize:536870912];
rel({relation})->.top;
(.top; .top >>;)->.all;
rel.all->.rels;
.rels out body;
way(r.rels)->.trail;
.trail out body;
node(w.trail); out skel qt;
(node(around.trail:4900)["highway"="trailhead"];
 way(around.trail:4900)["highway"="trailhead"];)->.heads;
.heads out body qt;
node(w.heads); out skel qt;
(node(around.trail:900)["amenity"="parking"];
 way(around.trail:900)["amenity"="parking"];)->.lots;
.lots out body qt;
node(w.lots); out skel qt;
way(around.trail:4900)
 ["highway"~"^(path|footway|steps|track|bridleway|pedestrian|service)$"]
 ->.foot;
.foot out body qt;
node(w.foot); out skel qt;
"""


def overpass_query(relation: int) -> str:
    """The query whose response holds all that ``build_trail`` reads."""
    return _QUERY.format(relation=int(relation))
