from __future__ import annotations

import math
import random
from typing import Any

EARTH_RADIUS_METERS = 6_371_000.0


def validate_lat_lng(lat: float, lng: float) -> bool:
    if not (math.isfinite(lat) and math.isfinite(lng)):
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute approximate surface distance in meters between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_METERS * c


def point_in_polygon(lat: float, lng: float, ring: list[list[float]]) -> bool:
    """Ray-casting point-in-polygon check. Ring vertices are [lng, lat] (GeoJSON order)."""
    if len(ring) < 3:
        return False
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]  # lng, lat
        xj, yj = ring[j][0], ring[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (
            lng < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _segments_intersect(p1: tuple[float, float], p2: tuple[float, float], q1: tuple[float, float], q2: tuple[float, float]) -> bool:
    def orient(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def on_segment(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> bool:
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])

    o1 = orient(p1, p2, q1)
    o2 = orient(p1, p2, q2)
    o3 = orient(q1, q2, p1)
    o4 = orient(q1, q2, p2)

    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    if o1 == 0 and on_segment(p1, p2, q1):
        return True
    if o2 == 0 and on_segment(p1, p2, q2):
        return True
    if o3 == 0 and on_segment(q1, q2, p1):
        return True
    if o4 == 0 and on_segment(q1, q2, p2):
        return True
    return False


def has_self_intersection(ring: list[list[float]]) -> bool:
    """Return True if a polygon ring has intersecting non-adjacent edges."""
    coords = ring[:-1] if len(ring) > 3 and ring[0] == ring[-1] else ring
    n = len(coords)
    if n < 3:
        return True
    edges = [((coords[i][0], coords[i][1]), (coords[(i + 1) % n][0], coords[(i + 1) % n][1])) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            # Adjacent edges share a vertex
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_intersect(edges[i][0], edges[i][1], edges[j][0], edges[j][1]):
                return True
    return False


def polygon_area_sq_meters(ring: list[list[float]]) -> float:
    """Approximate planar/spherical area of a polygon ring ([lng, lat]) in square meters."""
    coords = ring[:-1] if len(ring) > 3 and ring[0] == ring[-1] else ring
    if len(coords) < 3:
        return 0.0
    mean_lat = sum(c[1] for c in coords) / len(coords)
    lat_m = 111_132.92
    lng_m = 111_412.84 * math.cos(math.radians(mean_lat))
    pts = [(c[0] * lng_m, c[1] * lat_m) for c in coords]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def polygon_centroid(ring: list[list[float]]) -> tuple[float, float]:
    """Return (lat, lng) centroid of polygon ring ([lng, lat])."""
    coords = ring[:-1] if len(ring) > 3 and ring[0] == ring[-1] else ring
    if not coords:
        return 0.0, 0.0
    avg_lng = sum(c[0] for c in coords) / len(coords)
    avg_lat = sum(c[1] for c in coords) / len(coords)
    return avg_lat, avg_lng


def point_in_area_geometry(
    lat: float,
    lng: float,
    geometry_type: str,
    geometry_json: dict[str, Any],
    center_lat: float,
    center_lng: float,
    radius_meters: float | None,
) -> bool:
    if geometry_type == "CIRCLE":
        if radius_meters is None:
            return False
        return haversine_meters(lat, lng, center_lat, center_lng) <= radius_meters
    if geometry_type == "POLYGON":
        coords = geometry_json.get("coordinates") or []
        if not coords or not coords[0]:
            return False
        return point_in_polygon(lat, lng, coords[0])
    if geometry_type == "POINT":
        r = radius_meters or 20.0
        return haversine_meters(lat, lng, center_lat, center_lng) <= r
    return False


def approximate_circle_for_ping(lat: float, lng: float, radius_meters: float) -> tuple[float, float]:
    """Offset ping center randomly within 45% of approximate radius so exact location is hidden."""
    offset_dist = random.uniform(0.0, radius_meters * 0.45)
    bearing = random.uniform(0.0, 2.0 * math.pi)
    d_lat = (offset_dist * math.cos(bearing)) / EARTH_RADIUS_METERS
    d_lng = (offset_dist * math.sin(bearing)) / (EARTH_RADIUS_METERS * max(0.01, math.cos(math.radians(lat))))
    return round(lat + math.degrees(d_lat), 6), round(lng + math.degrees(d_lng), 6)
