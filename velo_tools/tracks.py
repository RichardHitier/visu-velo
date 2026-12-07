"""Ride tracks from intervals.icu, stored as data/intervals/<id>.json.

Each file holds a route summary shaped like the OpenRunner ones
(velo_tools.openrunner.load_route_summary), so /routes draws both alike.
A ride without GPS is stored too, with an empty polyline, so it is not
asked for again; load_tracks leaves it out.
"""

import json
from pathlib import Path

from velo_tools.intervals import clean_name

# About 10 m: invisible on the map, divides the points by 10 or more
TOLERANCE_DEG = 1e-4


def _offset(point, start, end):
    """Distance from point to the segment start-end, in degrees."""
    (y, x), (y1, x1), (y2, x2) = point, start, end
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy
    if length2 == 0:
        t = 0.0
    else:
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
    px, py = x1 + t * dx, y1 + t * dy
    return ((x - px) ** 2 + (y - py) ** 2) ** 0.5


def simplify(points, tolerance=TOLERANCE_DEG):
    """Douglas-Peucker: drop the points lying within tolerance (degrees)
    of the line their neighbours draw. Keeps the first and last point."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        far, index = 0.0, None
        for i in range(first + 1, last):
            offset = _offset(points[i], points[first], points[last])
            if offset > far:
                far, index = offset, i
        if index is not None and far > tolerance:
            keep[index] = True
            stack += [(first, index), (index, last)]
    return [p for p, kept in zip(points, keep) if kept]


def _encode_value(value):
    value = ~(value << 1) if value < 0 else value << 1
    chars = []
    while value >= 0x20:
        chars.append(chr((0x20 | (value & 0x1F)) + 63))
        value >>= 5
    chars.append(chr(value + 63))
    return "".join(chars)


def encode_polyline(points):
    """Google encoded polyline (precision 5) of [(lat, lon), ...]."""
    encoded = []
    last_lat = last_lon = 0
    for lat, lon in points:
        lat, lon = round(lat * 1e5), round(lon * 1e5)
        encoded.append(_encode_value(lat - last_lat))
        encoded.append(_encode_value(lon - last_lon))
        last_lat, last_lon = lat, lon
    return "".join(encoded)


def _rounded(value, digits=None):
    return None if value is None else round(value, digits)


def ride_to_route(activity, points):
    """Route summary of one intervals.icu ride and its GPS points."""
    return {
        "id": str(activity["id"]),
        "source": "intervals",
        "name": clean_name(activity.get("name")),
        "activity": activity.get("type") or "Ride",
        "distance_km": _rounded((activity.get("distance") or 0) / 1000, 1),
        "dplus": _rounded(activity.get("total_elevation_gain")),
        "date": activity["start_date_local"][:10],
        "polyline": encode_polyline(simplify(points)),
        "start": None,
        "loop_type": None,
        "passes": [],
    }


def track_path(data_dir, activity_id):
    return Path(data_dir) / f"{activity_id}.json"


def save_track(data_dir, route):
    """Write route to data_dir/<id>.json (written aside, then renamed, so
    the site never reads half a file)."""
    path = track_path(data_dir, route["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(route, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_tracks(data_dir):
    """Ride summaries of data_dir that have a track, most recent first."""
    routes = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in Path(data_dir).glob("*.json")
    ]
    routes = [r for r in routes if r["polyline"]]
    return sorted(routes, key=lambda r: r["date"], reverse=True)
