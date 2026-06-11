from dataclasses import dataclass
from typing import List, Sequence

from django.conf import settings

from .route_matcher import CandidateFuelStop


@dataclass
class FuelPurchase:
    station: CandidateFuelStop
    gallons_to_next_stop: float
    miles_to_next_stop: float
    estimated_cost: float


def _unique_by_station(candidates: Sequence[CandidateFuelStop]) -> list[CandidateFuelStop]:
    seen: set[int] = set()
    unique: list[CandidateFuelStop] = []
    for candidate in candidates:
        if candidate.station.id in seen:
            continue
        seen.add(candidate.station.id)
        unique.append(candidate)
    return unique


def choose_fuel_stops(
    candidates: Sequence[CandidateFuelStop],
    total_distance_miles: float,
    max_range_miles: float | None = None,
    mpg: float | None = None,
) -> tuple[list[FuelPurchase], list[str]]:
    """
    Practical route fuel-stop optimizer.

    Strategy:
    1. Pick a cost-effective station near the route start as the first purchase point.
    2. While the remaining trip is more than vehicle range, choose the cheapest reachable station in the next range window.
       We prefer the latter part of the 500-mile window so we do not create unnecessary stops.
    3. Calculate gallons purchased at each chosen station for the next leg.

    This keeps the logic simple, predictable, and easy to validate.
    """
    max_range_miles = max_range_miles or settings.VEHICLE_MAX_RANGE_MILES
    mpg = mpg or settings.VEHICLE_MPG
    warnings: list[str] = []

    if total_distance_miles <= 0:
        return [], ["Route distance is zero or missing."]

    candidates = _unique_by_station(sorted(candidates, key=lambda c: (c.distance_from_start_miles, c.price)))
    if not candidates:
        return [], ["No fuel stations were available near the route. Import/geocode fuel data first."]

    chosen: list[CandidateFuelStop] = []

    # Start-area purchase point: choose cheapest station in the first 100 miles.
    start_window_end = min(100.0, total_distance_miles)
    start_candidates = [c for c in candidates if 0 <= c.distance_from_start_miles <= start_window_end]
    if start_candidates:
        first = min(start_candidates, key=lambda c: (c.price, c.distance_from_start_miles))
    else:
        # If no station is very close to start, use the earliest available candidate within range.
        reachable_start = [c for c in candidates if 0 <= c.distance_from_start_miles <= max_range_miles]
        if not reachable_start:
            return [], ["No reachable station found within the first 500 miles."]
        first = min(reachable_start, key=lambda c: (c.distance_from_start_miles, c.price))
        warnings.append("No station found in the first 100 miles; using the earliest reachable station.")

    chosen.append(first)
    current_mile = max(0.0, first.distance_from_start_miles)

    # Select further stops. Prefer 60%-100% of the tank range to avoid unnecessary frequent stops.
    while total_distance_miles - current_mile > max_range_miles:
        soft_start = current_mile + (max_range_miles * 0.60)
        hard_end = current_mile + max_range_miles

        window = [
            c for c in candidates
            if soft_start <= c.distance_from_start_miles <= hard_end
            and c.station.id not in {chosen_stop.station.id for chosen_stop in chosen}
        ]

        if not window:
            # Fallback: any station that still keeps us inside the 500-mile range.
            window = [
                c for c in candidates
                if current_mile < c.distance_from_start_miles <= hard_end
                and c.station.id not in {chosen_stop.station.id for chosen_stop in chosen}
            ]

        if not window:
            warnings.append(
                f"No fuel station found between mile {round(current_mile, 2)} and {round(hard_end, 2)}. "
                "Try geocoding more stations or increasing FUEL_CORRIDOR_MILES."
            )
            break

        # Cost first, but don't pick a barely-forward station when another similarly priced option is near the end of the range.
        next_stop = min(window, key=lambda c: (c.price, -c.distance_from_start_miles))
        chosen.append(next_stop)
        current_mile = next_stop.distance_from_start_miles

    # Convert selected stops into purchases for the next leg.
    purchases: list[FuelPurchase] = []
    chosen_sorted = sorted(chosen, key=lambda c: c.distance_from_start_miles)
    for idx, stop in enumerate(chosen_sorted):
        next_mile = total_distance_miles if idx == len(chosen_sorted) - 1 else chosen_sorted[idx + 1].distance_from_start_miles
        miles_to_next = max(0.0, next_mile - stop.distance_from_start_miles)
        if miles_to_next > max_range_miles:
            warnings.append(
                f"Leg from mile {round(stop.distance_from_start_miles, 2)} to {round(next_mile, 2)} exceeds 500 miles."
            )
        gallons = miles_to_next / mpg
        purchases.append(
            FuelPurchase(
                station=stop,
                gallons_to_next_stop=round(gallons, 2),
                miles_to_next_stop=round(miles_to_next, 2),
                estimated_cost=round(gallons * stop.price, 2),
            )
        )

    return purchases, warnings


def total_fuel_cost(purchases: Sequence[FuelPurchase]) -> float:
    return round(sum(p.estimated_cost for p in purchases), 2)
