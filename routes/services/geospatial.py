import math
from typing import Iterable, List, Sequence, Tuple

Coordinate = Tuple[float, float]  # (latitude, longitude)
EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(a: Coordinate, b: Coordinate) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(value))


def route_coordinates_from_geojson(route_geojson: dict) -> List[Coordinate]:
    """Convert ORS GeoJSON [lon, lat] coordinates into [(lat, lon), ...]."""
    if not route_geojson:
        return []

    if route_geojson.get("type") == "FeatureCollection":
        features = route_geojson.get("features", [])
        if not features:
            return []
        coordinates = features[0].get("geometry", {}).get("coordinates", [])
    elif route_geojson.get("type") == "Feature":
        coordinates = route_geojson.get("geometry", {}).get("coordinates", [])
    else:
        coordinates = route_geojson.get("coordinates", [])

    return [(float(lat), float(lon)) for lon, lat in coordinates if lon is not None and lat is not None]


def cumulative_route_miles(route_points: Sequence[Coordinate]) -> List[float]:
    totals = [0.0]
    for idx in range(1, len(route_points)):
        totals.append(totals[-1] + haversine_miles(route_points[idx - 1], route_points[idx]))
    return totals


def nearest_route_position(point: Coordinate, route_points: Sequence[Coordinate], cumulative_miles: Sequence[float]) -> Tuple[float, float]:
    """
    Returns (distance_to_route_miles, nearest_mile_marker).
    This uses nearest route vertex for speed; fast approximation suitable for route matching and fast on typical route polylines.
    """
    best_distance = float("inf")
    best_mile = 0.0
    for idx, route_point in enumerate(route_points):
        distance = haversine_miles(point, route_point)
        if distance < best_distance:
            best_distance = distance
            best_mile = cumulative_miles[idx]
    return best_distance, best_mile


def expanded_bounds(route_points: Sequence[Coordinate], padding_degrees: float = 1.0) -> Tuple[float, float, float, float]:
    lats = [lat for lat, _lon in route_points]
    lons = [lon for _lat, lon in route_points]
    return (
        min(lats) - padding_degrees,
        max(lats) + padding_degrees,
        min(lons) - padding_degrees,
        max(lons) + padding_degrees,
    )


def point_in_bounds(point: Coordinate, bounds: Tuple[float, float, float, float]) -> bool:
    lat, lon = point
    min_lat, max_lat, min_lon, max_lon = bounds
    return min_lat <= lat <= max_lat and min_lon <= lon <= max_lon
