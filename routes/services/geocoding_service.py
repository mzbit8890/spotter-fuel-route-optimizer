import requests
from django.conf import settings

from routes.models import FuelStation, GeocodeCache
from .constants import US_STATE_CENTROIDS


class StationGeocodingError(Exception):
    pass


class StationGeocoder:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, timeout: int = 20):
        self.api_key = api_key or settings.ORS_API_KEY
        self.base_url = (base_url or settings.ORS_BASE_URL).rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise StationGeocodingError("ORS_API_KEY is missing. Add it to .env before geocoding stations.")

    def _search(self, query: str) -> tuple[float, float, float | None, dict]:
        cached = GeocodeCache.objects.filter(query__iexact=query).first()
        if cached:
            return cached.latitude, cached.longitude, cached.confidence, cached.raw_response

        response = requests.get(
            f"{self.base_url}/geocode/search",
            params={"api_key": self.api_key, "text": query, "boundary.country": "USA", "size": 1},
            timeout=self.timeout,
        )
        if response.status_code >= 400:
            raise StationGeocodingError(f"Geocoding failed for {query}: {response.status_code} {response.text[:200]}")

        payload = response.json()
        features = payload.get("features", [])
        if not features:
            raise StationGeocodingError(f"No geocoding result for {query}")

        feature = features[0]
        lon, lat = feature["geometry"]["coordinates"]
        confidence = feature.get("properties", {}).get("confidence")
        GeocodeCache.objects.update_or_create(
            query=query,
            defaults={
                "provider": "openrouteservice",
                "latitude": float(lat),
                "longitude": float(lon),
                "confidence": confidence,
                "raw_response": feature,
            },
        )
        return float(lat), float(lon), confidence, feature

    def geocode_station(self, station: FuelStation, use_city_fallback: bool = True) -> bool:
        # The source CSV lacks zip/lat/lng, so address+city+state is attempted first.
        address_query = f"{station.name}, {station.address}, {station.city}, {station.state}, USA"
        try:
            lat, lon, _confidence, _raw = self._search(address_query)
            precision = FuelStation.GeocodingPrecision.EXACT
        except StationGeocodingError:
            if not use_city_fallback:
                return False
            try:
                city_query = f"{station.city}, {station.state}, USA"
                lat, lon, _confidence, _raw = self._search(city_query)
                precision = FuelStation.GeocodingPrecision.CITY
            except StationGeocodingError:
                centroid = US_STATE_CENTROIDS.get(station.state)
                if not centroid:
                    return False
                lat, lon = centroid
                precision = FuelStation.GeocodingPrecision.STATE

        station.latitude = lat
        station.longitude = lon
        station.geocoding_precision = precision
        station.save(update_fields=["latitude", "longitude", "geocoding_precision", "updated_at"])
        return True
