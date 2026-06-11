import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Tuple

import requests
from django.conf import settings

from routes.models import GeocodeCache, RouteCache


class RoutingServiceError(Exception):
    pass


@dataclass
class RouteResult:
    start_location: str
    finish_location: str
    start_coordinates: Tuple[float, float]  # lat, lon
    finish_coordinates: Tuple[float, float]
    total_distance_miles: float
    route_geojson: Dict[str, Any]
    api_call_count: int
    from_cache: bool


class OpenRouteServiceClient:
    """
    Thin wrapper around OpenRouteService.

    Keeps external routing provider usage low by caching geocoding and route results.
    - geocode start location
    - geocode finish location
    - get one driving route

    Results are stored in DB caches so repeated requests are much faster.
    """

    def __init__(self, api_key: str | None = None, base_url: str | None = None, timeout: int = 20):
        self.api_key = api_key or settings.ORS_API_KEY
        self.base_url = (base_url or settings.ORS_BASE_URL).rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise RoutingServiceError("ORS_API_KEY is missing. Add it to .env before calling the route API.")

    def _route_key(self, start_location: str, finish_location: str) -> str:
        raw = f"{start_location.strip().lower()}::{finish_location.strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def geocode_us_location(self, location: str) -> tuple[float, float, int]:
        query = f"{location.strip()}, USA"
        cached = GeocodeCache.objects.filter(query__iexact=query).first()
        if cached:
            return cached.latitude, cached.longitude, 0

        response = requests.get(
            f"{self.base_url}/geocode/search",
            params={"api_key": self.api_key, "text": query, "boundary.country": "USA", "size": 1},
            timeout=self.timeout,
        )
        if response.status_code >= 400:
            raise RoutingServiceError(f"Geocoding failed for '{location}': {response.status_code} {response.text[:300]}")

        payload = response.json()
        features = payload.get("features", [])
        if not features:
            raise RoutingServiceError(f"Could not geocode location inside the USA: {location}")

        coordinates = features[0]["geometry"]["coordinates"]  # [lon, lat]
        lon, lat = float(coordinates[0]), float(coordinates[1])
        confidence = features[0].get("properties", {}).get("confidence")
        GeocodeCache.objects.update_or_create(
            query=query,
            defaults={
                "latitude": lat,
                "longitude": lon,
                "provider": "openrouteservice",
                "confidence": confidence,
                "raw_response": features[0],
            },
        )
        return lat, lon, 1

    def directions_geojson(self, start_lat: float, start_lon: float, finish_lat: float, finish_lon: float) -> tuple[dict, float, int]:
        response = requests.post(
            f"{self.base_url}/v2/directions/driving-car/geojson",
            headers={"Authorization": self.api_key, "Content-Type": "application/json"},
            json={
                "coordinates": [[start_lon, start_lat], [finish_lon, finish_lat]],
                "units": "mi",
                "radiuses": [5000, 5000],
            },
            timeout=self.timeout,
        )
        if response.status_code >= 400:
            raise RoutingServiceError(f"Route request failed: {response.status_code} {response.text[:300]}")

        route_geojson = response.json()
        features = route_geojson.get("features", [])
        if not features:
            raise RoutingServiceError("Routing API returned no route features.")

        summary = features[0].get("properties", {}).get("summary", {})
        distance = summary.get("distance")
        if distance is None:
            raise RoutingServiceError("Routing API returned route without distance summary.")

        distance_miles = float(distance)
        if distance_miles <= 0:
            raise RoutingServiceError(
                "No route found between start and finish locations. Please provide more specific USA locations."
            )

        # With units='mi', ORS returns summary distance in miles.
        return route_geojson, distance_miles, 1

    def get_route(self, start_location: str, finish_location: str) -> RouteResult:
        key = self._route_key(start_location, finish_location)
        cached = RouteCache.objects.filter(route_key=key).first()
        if cached:
            return RouteResult(
                start_location=cached.start_location,
                finish_location=cached.finish_location,
                start_coordinates=(cached.start_latitude, cached.start_longitude),
                finish_coordinates=(cached.finish_latitude, cached.finish_longitude),
                total_distance_miles=float(cached.total_distance_miles),
                route_geojson=cached.route_geojson,
                api_call_count=0,
                from_cache=True,
            )

        api_calls = 0
        start_lat, start_lon, calls = self.geocode_us_location(start_location)
        api_calls += calls
        finish_lat, finish_lon, calls = self.geocode_us_location(finish_location)
        api_calls += calls
        route_geojson, distance_miles, calls = self.directions_geojson(start_lat, start_lon, finish_lat, finish_lon)
        api_calls += calls

        RouteCache.objects.update_or_create(
            route_key=key,
            defaults={
                "start_location": start_location,
                "finish_location": finish_location,
                "start_latitude": start_lat,
                "start_longitude": start_lon,
                "finish_latitude": finish_lat,
                "finish_longitude": finish_lon,
                "total_distance_miles": Decimal(str(round(distance_miles, 2))),
                "route_geojson": route_geojson,
                "provider": "openrouteservice",
                "api_call_count": api_calls,
            },
        )

        return RouteResult(
            start_location=start_location,
            finish_location=finish_location,
            start_coordinates=(start_lat, start_lon),
            finish_coordinates=(finish_lat, finish_lon),
            total_distance_miles=distance_miles,
            route_geojson=route_geojson,
            api_call_count=api_calls,
            from_cache=False,
        )
