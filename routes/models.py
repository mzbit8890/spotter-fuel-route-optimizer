from django.db import models
from django.utils import timezone


class FuelStation(models.Model):
    class GeocodingPrecision(models.TextChoices):
        EXACT = "exact", "Exact station/address"
        CITY = "city", "City/state"
        STATE = "state", "State centroid fallback"
        UNKNOWN = "unknown", "Unknown"

    opis_truckstop_id = models.PositiveIntegerField(unique=True, db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=120, db_index=True)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.PositiveIntegerField(null=True, blank=True)
    retail_price = models.DecimalField(max_digits=8, decimal_places=4, db_index=True)
    latitude = models.FloatField(null=True, blank=True, db_index=True)
    longitude = models.FloatField(null=True, blank=True, db_index=True)
    geocoding_precision = models.CharField(
        max_length=20,
        choices=GeocodingPrecision.choices,
        default=GeocodingPrecision.UNKNOWN,
    )
    source_file = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["state", "retail_price"]),
            models.Index(fields=["latitude", "longitude"]),
            models.Index(fields=["state", "city"]),
        ]
        ordering = ["retail_price", "state", "city"]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state}) - ${self.retail_price}"


class GeocodeCache(models.Model):
    query = models.CharField(max_length=500, unique=True, db_index=True)
    provider = models.CharField(max_length=50, default="openrouteservice")
    latitude = models.FloatField()
    longitude = models.FloatField()
    confidence = models.FloatField(null=True, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["provider", "query"])]

    def __str__(self):
        return f"{self.query} -> ({self.latitude}, {self.longitude})"


class RouteCache(models.Model):
    route_key = models.CharField(max_length=128, unique=True, db_index=True)
    start_location = models.CharField(max_length=255)
    finish_location = models.CharField(max_length=255)
    start_latitude = models.FloatField()
    start_longitude = models.FloatField()
    finish_latitude = models.FloatField()
    finish_longitude = models.FloatField()
    total_distance_miles = models.DecimalField(max_digits=10, decimal_places=2)
    route_geojson = models.JSONField()
    provider = models.CharField(max_length=50, default="openrouteservice")
    api_call_count = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["start_location", "finish_location"])]

    def __str__(self):
        return f"{self.start_location} -> {self.finish_location} ({self.total_distance_miles} mi)"


class RouteRequestLog(models.Model):
    start_location = models.CharField(max_length=255)
    finish_location = models.CharField(max_length=255)
    total_distance_miles = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    estimated_total_fuel_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_stop_count = models.PositiveSmallIntegerField(default=0)
    external_api_call_count = models.PositiveSmallIntegerField(default=0)
    response_time_ms = models.PositiveIntegerField(default=0)
    was_route_cached = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
