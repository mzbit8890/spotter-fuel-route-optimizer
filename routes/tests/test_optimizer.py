from decimal import Decimal
from types import SimpleNamespace

from routes.services.optimizer import choose_fuel_stops, total_fuel_cost
from routes.services.route_matcher import CandidateFuelStop


def candidate(station_id, mile, price, state="TX"):
    station = SimpleNamespace(
        id=station_id,
        opis_truckstop_id=station_id,
        name=f"Station {station_id}",
        address="I-35",
        city="Demo",
        state=state,
        retail_price=Decimal(str(price)),
        latitude=30.0,
        longitude=-97.0,
    )
    return CandidateFuelStop(
        station=station,
        distance_from_start_miles=mile,
        distance_from_route_miles=2.0,
        location_precision="city",
    )


def test_optimizer_selects_stops_within_500_mile_range():
    candidates = [
        candidate(1, 20, 3.40),
        candidate(2, 420, 3.30),
        candidate(3, 470, 3.20),
        candidate(4, 870, 3.10),
        candidate(5, 940, 3.50),
    ]

    purchases, warnings = choose_fuel_stops(candidates, total_distance_miles=1100, max_range_miles=500, mpg=10)

    assert len(purchases) >= 2
    assert all(p.miles_to_next_stop <= 500 for p in purchases)
    assert total_fuel_cost(purchases) > 0


def test_optimizer_returns_warning_when_no_candidates():
    purchases, warnings = choose_fuel_stops([], total_distance_miles=900, max_range_miles=500, mpg=10)

    assert purchases == []
    assert warnings
