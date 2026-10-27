"""Build web/src/features/storage-map/neighborhood.json from OpenStreetMap.

1. Download the area around the warehouse with Overpass (one query, save as hood.json):
   [out:json][timeout:120];(
     way["building"](25.8490,-80.3410,25.8600,-80.3290);
     way["highway"](25.8490,-80.3410,25.8600,-80.3290);
     way["railway"](25.8490,-80.3410,25.8600,-80.3290);
     way["natural"="water"](25.8490,-80.3410,25.8600,-80.3290);
     way["waterway"](25.8490,-80.3410,25.8600,-80.3290);
     way["landuse"](25.8490,-80.3410,25.8600,-80.3290);
     way["leisure"](25.8490,-80.3410,25.8600,-80.3290);
     way["amenity"="parking"](25.8490,-80.3410,25.8600,-80.3290););
   out tags geom;
2. python scripts/storage_neighborhood_osm.py hood.json neighborhood.json 25.8540 -80.3350 1313854422 south
   (1313854422 is the OSM building of 8404 NW 90th St; its docks face south.)
3. Copy "placement" and host "label" from the current neighborhood.json, then replace it.

Data © OpenStreetMap contributors, ODbL.

Original usage notes:
Convert an Overpass dump into the compact neighborhood file the 3D map loads.

Usage: python -I osm_convert.py <hood.json> <out.json> <lat> <lon> [host_way_id] [dock_side]

Output frame (meters): origin at the host building center, X along the host
building's long axis, Z perpendicular. The scene maps this frame onto the model.
dock_side: "south" or "north" picks which long side of the host is the dock face (-Z).
"""
import json
import math
import sys

src, dst, lat0, lon0 = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
host_id = int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] != "auto" else None
dock_side = sys.argv[6] if len(sys.argv) > 6 else "auto"
RADIUS = 650.0

M_LAT = 110574.0
M_LON = 111320.0 * math.cos(math.radians(lat0))


def enu(lat, lon):
    """East (x) / south (z) meters from the anchor."""
    return ((lon - lon0) * M_LON, -(lat - lat0) * M_LAT)


data = json.load(open(src, encoding="utf-8"))
elements = data.get("elements", [])


def ring(element):
    return [enu(p["lat"], p["lon"]) for p in element.get("geometry", []) if p]


def area(points):
    total = 0.0
    for i in range(len(points)):
        x1, z1 = points[i]
        x2, z2 = points[(i + 1) % len(points)]
        total += x1 * z2 - x2 * z1
    return total / 2


def contains(points, x, z):
    inside = False
    j = len(points) - 1
    for i in range(len(points)):
        xi, zi = points[i]
        xj, zj = points[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def min_rect(points):
    """Minimum-area bounding rectangle: (angle, center, long, short)."""
    best = None
    h = hull(points)
    for i in range(len(h)):
        x1, z1 = h[i]
        x2, z2 = h[(i + 1) % len(h)]
        angle = math.atan2(z2 - z1, x2 - x1)
        c, s = math.cos(-angle), math.sin(-angle)
        rx = [x * c - z * s for x, z in h]
        rz = [x * s + z * c for x, z in h]
        w, d = max(rx) - min(rx), max(rz) - min(rz)
        if best is None or w * d < best[0]:
            cx, cz = (max(rx) + min(rx)) / 2, (max(rz) + min(rz)) / 2
            # back to ENU
            bc, bs = math.cos(angle), math.sin(angle)
            center = (cx * bc - cz * bs, cx * bs + cz * bc)
            if w >= d:
                best = (w * d, angle, center, w, d)
            else:
                best = (w * d, angle + math.pi / 2, center, d, w)
    _, angle, center, long_side, short_side = best
    return angle, center, long_side, short_side


# ---------------------------------------------------------------- host building
buildings = [e for e in elements if e["type"] == "way" and "building" in e.get("tags", {})]
host = None
if host_id is not None:
    host = next((b for b in buildings if b["id"] == host_id), None)
if host is None:
    for b in buildings:
        pts = ring(b)
        if len(pts) > 3 and contains(pts, 0.0, 0.0):
            host = b
            break
if host is None:
    near = sorted(buildings, key=lambda b: min(math.hypot(x, z) for x, z in ring(b)) - abs(area(ring(b))) / 5000)
    host = near[0]

host_pts = ring(host)
angle, center, long_side, short_side = min_rect(host_pts)
# Make X point roughly east so the frame is stable, then pick the dock side.
if math.cos(angle) < 0:
    angle += math.pi
cos_a, sin_a = math.cos(angle), math.sin(angle)


def to_frame(p):
    x, z = p[0] - center[0], p[1] - center[1]
    fx = x * cos_a + z * sin_a
    fz = -x * sin_a + z * cos_a
    return fx, fz


flip = 1.0
# In the frame, -Z is the dock face. With X pointing east, -Z is the north side.
if dock_side == "south":
    flip = -1.0


def frame(p):
    fx, fz = to_frame(p)
    return [round(fx * flip, 1), round(fz * flip, 1)]


def keep(points):
    return any(math.hypot(x, z) < RADIUS for x, z in points)


ROAD_WIDTH = {
    "motorway": 16, "trunk": 14, "primary": 12, "secondary": 11, "tertiary": 10,
    "unclassified": 8, "residential": 7.5, "service": 5.5, "motorway_link": 8,
    "trunk_link": 8, "primary_link": 8, "secondary_link": 7, "tertiary_link": 7,
}
GREEN_LANDUSE = {"grass", "meadow", "forest", "recreation_ground", "village_green", "orchard", "farmland"}
GREEN_LEISURE = {"park", "pitch", "golf_course", "garden", "playground", "nature_reserve"}
WATER_LANDUSE = {"reservoir", "basin"}

out = {
    "attribution": "© OpenStreetMap contributors (ODbL)",
    "address": "8404 NW 90th St, Medley, FL 33166",
    "anchor": {"lat": lat0, "lon": lon0},
    "host": {
        "id": host["id"],
        "length": round(long_side, 1),
        "width": round(short_side, 1),
        "headingDeg": round(math.degrees(angle) * -1 % 360, 1),
        "footprint": [frame(p) for p in host_pts],
    },
    "buildings": [],
    "roads": [],
    "rails": [],
    "water": [],
    "waterways": [],
    "green": [],
    "parking": [],
    "landuse": [],
}

for e in elements:
    tags = e.get("tags", {})
    if e["type"] != "way" or e is host:
        continue
    pts = ring(e)
    if len(pts) < 2 or not keep(pts):
        continue
    poly = [frame(p) for p in pts]
    closed = len(pts) > 3 and pts[0] == pts[-1]
    if "building" in tags and closed:
        height = None
        if "height" in tags:
            try:
                height = float(tags["height"].split()[0])
            except ValueError:
                height = None
        if height is None and "building:levels" in tags:
            try:
                height = float(tags["building:levels"]) * 4.2
            except ValueError:
                height = None
        if height is None:
            kind = tags["building"]
            height = 10.0 if kind in ("industrial", "warehouse", "commercial", "retail") else 4.5 if kind in ("house", "residential", "detached", "static_caravan") else 7.0
        out["buildings"].append({"p": poly[:-1], "h": round(height, 1)})
    elif "highway" in tags and tags["highway"] in ROAD_WIDTH:
        out["roads"].append({"p": poly, "w": ROAD_WIDTH[tags["highway"]], "k": tags["highway"], "n": tags.get("name", "")})
    elif "railway" in tags and tags["railway"] in ("rail", "siding", "spur", "industrial"):
        out["rails"].append({"p": poly})
    elif tags.get("natural") == "water" or tags.get("landuse") in WATER_LANDUSE:
        if closed:
            out["water"].append(poly[:-1])
    elif "waterway" in tags:
        width = 12 if tags["waterway"] in ("canal", "river") else 4
        out["waterways"].append({"p": poly, "w": width})
    elif tags.get("amenity") == "parking" and closed:
        out["parking"].append(poly[:-1])
    elif (tags.get("landuse") in GREEN_LANDUSE or tags.get("leisure") in GREEN_LEISURE) and closed:
        out["green"].append(poly[:-1])
    elif tags.get("landuse") in ("industrial", "commercial", "retail") and closed:
        out["landuse"].append(poly[:-1])

json.dump(out, open(dst, "w", encoding="utf-8"), separators=(",", ":"))
print("host", host["id"], host.get("tags"), "long", round(long_side), "short", round(short_side), "heading", out["host"]["headingDeg"])
for key in ("buildings", "roads", "rails", "water", "waterways", "green", "parking", "landuse"):
    print(key, len(out[key]))
