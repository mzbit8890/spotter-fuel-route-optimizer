import time

from django.core.management.base import BaseCommand

from routes.models import FuelStation
from routes.services.geocoding_service import StationGeocoder, StationGeocodingError


class Command(BaseCommand):
    help = "Geocode fuel stations and cache their coordinates. Use state filters to stay inside free API quotas."

    def add_arguments(self, parser):
        parser.add_argument("--states", type=str, default="", help="Comma-separated state list, e.g. TX,OK,AR")
        parser.add_argument("--limit", type=int, default=200, help="Maximum stations to geocode in this run")
        parser.add_argument("--sleep", type=float, default=0.2, help="Seconds to wait between API calls")
        parser.add_argument("--cheapest-first", action="store_true", help="Geocode cheaper stations first")

    def handle(self, *args, **options):
        states = [state.strip().upper() for state in options["states"].split(",") if state.strip()]
        limit = options["limit"]
        sleep_seconds = options["sleep"]

        queryset = FuelStation.objects.filter(latitude__isnull=True, longitude__isnull=True)
        if states:
            queryset = queryset.filter(state__in=states)
        queryset = queryset.order_by("retail_price" if options["cheapest_first"] else "state", "city")[:limit]

        geocoder = StationGeocoder()
        success_count = 0
        fail_count = 0

        for station in queryset:
            try:
                ok = geocoder.geocode_station(station)
                success_count += int(ok)
                fail_count += int(not ok)
                self.stdout.write(f"geocoded={ok} {station.opis_truckstop_id} {station.name} {station.city}, {station.state}")
            except StationGeocodingError as exc:
                fail_count += 1
                self.stdout.write(self.style.WARNING(f"failed {station.opis_truckstop_id}: {exc}"))
            time.sleep(sleep_seconds)

        self.stdout.write(self.style.SUCCESS(f"Done. Success: {success_count}, Failed: {fail_count}"))
