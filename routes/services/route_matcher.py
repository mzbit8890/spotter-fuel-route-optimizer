from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, List, Sequence

from django.conf import settings
from django.db.models import Q

from routes.models import FuelStation
from .constants import US_STATE_BOUNDS, US_STATE_CENTROIDS
from .geospatial import (
    Coordinate,
    cumulative_route_miles,
    expanded_bounds,
    nearest_route_position,
    point_in_bounds,
)


@dataclass
class CandidateFuelStop:
    station: FuelStation
    distance_from_start_miles: float
    distance_from_route_miles: float
    location_precision: str

    @property
    def price(self) -> float:
        return float(self.station.retail_price)


def route_states(route_points: Sequence[Coordinate]) -> set[str]:
    states: set[str] = set()
    for point in route_points[:: max(1, len(route_points) // 300)]:
        for state, bounds in US_STATE_BOUNDS.items():
            if point_in_bounds(point, bounds):
                states.add(state)
    return states


def _candidate_queryset(route_points: Sequence[Coordinate], states: set[str]):
    min_lat, max_lat, min_lon, max_lon = expanded_bounds(route_points, padding_degrees=1.0)
    return FuelStation.objects.filter(
        state__in=states,
        latitude__isnull=False,
        longitude__isnull=False,
        latitude__gte=min_lat,
        latitude__lte=max_lat,
        longitude__gte=min_lon,
        longitude__lte=max_lon,
    ).only(
        "id",
        "opis_truckstop_id",
        "name",
        "address",
        "city",
        "state",
        "retail_price",
        "latitude",
        "longitude",
        "geocoding_precision",
    )


def match_stations_to_route(route_points: Sequence[Coordinate], corridor_miles: float | None = None) -> list[CandidateFuelStop]:
    corridor_miles = corridor_miles or settings.FUEL_CORRIDOR_MILES
    if len(route_points) < 2:
        return []

    cumulative = cumulative_route_miles(route_points)
    states = route_states(route_points)
    if not states:
        return []

    candidates: list[CandidateFuelStop] = []
    for station in _candidate_queryset(route_points, states).iterator(chunk_size=1000):
        distance_to_route, mile_marker = nearest_route_position(
            (station.latitude, station.longitude), route_points, cumulative
        )
        if distance_to_route <= corridor_miles:
            candidates.append(
                CandidateFuelStop(
                    station=station,
                    distance_from_start_miles=round(mile_marker, 2),
                    distance_from_route_miles=round(distance_to_route, 2),
                    location_precision=station.geocoding_precision,
                )
            )

    candidates.sort(key=lambda candidate: candidate.distance_from_start_miles)
    return candidates


def fallback_state_candidates(route_points: Sequence[Coordinate]) -> list[CandidateFuelStop]:
    """
    Fallback used when exact station coordinates are unavailable.
    Exact station matching is preferred when stations have been geocoded.
    """
    if len(route_points) < 2:
        return []

    cumulative = cumulative_route_miles(route_points)
    states = route_states(route_points)
    fallback: list[CandidateFuelStop] = []

    for state in states:
        centroid = US_STATE_CENTROIDS.get(state)
        if not centroid:
            continue
        station = FuelStation.objects.filter(state=state).order_by("retail_price").first()
        if not station:
            continue
        distance_to_route, mile_marker = nearest_route_position(centroid, route_points, cumulative)
        station.latitude, station.longitude = centroid
        station.geocoding_precision = FuelStation.GeocodingPrecision.STATE
        fallback.append(
            CandidateFuelStop(
                station=station,
                distance_from_start_miles=round(mile_marker, 2),
                distance_from_route_miles=round(distance_to_route, 2),
                location_precision=FuelStation.GeocodingPrecision.STATE,
            )
        )

    fallback.sort(key=lambda candidate: candidate.distance_from_start_miles)
    return fallback
