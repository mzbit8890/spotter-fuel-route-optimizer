from typing import Sequence

from .optimizer import FuelPurchase, total_fuel_cost


def fuel_purchase_to_dict(purchase: FuelPurchase) -> dict:
    station = purchase.station.station
    return {
        "opis_truckstop_id": station.opis_truckstop_id,
        "name": station.name,
        "address": station.address,
        "city": station.city,
        "state": station.state,
        "price_per_gallon": float(station.retail_price),
        "latitude": station.latitude,
        "longitude": station.longitude,
        "location_precision": purchase.station.location_precision,
        "distance_from_start_miles": purchase.station.distance_from_start_miles,
        "distance_from_route_miles": purchase.station.distance_from_route_miles,
        "miles_to_next_stop_or_finish": purchase.miles_to_next_stop,
        "gallons_to_next_stop_or_finish": purchase.gallons_to_next_stop,
        "estimated_cost_to_next_stop_or_finish": purchase.estimated_cost,
    }


def build_route_response(route_result, purchases: Sequence[FuelPurchase], warnings: list[str], response_time_ms: int) -> dict:
    return {
        "start_location": route_result.start_location,
        "finish_location": route_result.finish_location,
        "total_distance_miles": round(route_result.total_distance_miles, 2),
        "vehicle": {
            "max_range_miles": 500,
            "mpg": 10,
            "assumed_tank_capacity_gallons": 50,
        },
        "fuel_stops": [fuel_purchase_to_dict(purchase) for purchase in purchases],
        "estimated_total_fuel_cost": total_fuel_cost(purchases),
        "map": {
            "provider": "openrouteservice",
            "format": "GeoJSON",
            "route_geojson": route_result.route_geojson,
        },
        "performance": {
            "response_time_ms": response_time_ms,
            "external_api_call_count": route_result.api_call_count,
            "route_cache_hit": route_result.from_cache,
            "note": "Fuel prices are read from PostgreSQL, not from the CSV during API requests.",
        },
        "warnings": warnings,
    }
