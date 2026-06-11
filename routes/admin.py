from django.contrib import admin
from .models import FuelStation, GeocodeCache, RouteCache, RouteRequestLog


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = ("opis_truckstop_id", "name", "city", "state", "retail_price", "geocoding_precision")
    list_filter = ("state", "geocoding_precision")
    search_fields = ("name", "city", "state", "opis_truckstop_id")
    ordering = ("retail_price",)


@admin.register(GeocodeCache)
class GeocodeCacheAdmin(admin.ModelAdmin):
    list_display = ("query", "provider", "latitude", "longitude", "updated_at")
    search_fields = ("query",)


@admin.register(RouteCache)
class RouteCacheAdmin(admin.ModelAdmin):
    list_display = ("start_location", "finish_location", "total_distance_miles", "api_call_count", "updated_at")
    search_fields = ("start_location", "finish_location")


@admin.register(RouteRequestLog)
class RouteRequestLogAdmin(admin.ModelAdmin):
    list_display = (
        "start_location",
        "finish_location",
        "total_distance_miles",
        "estimated_total_fuel_cost",
        "fuel_stop_count",
        "external_api_call_count",
        "response_time_ms",
        "created_at",
    )
