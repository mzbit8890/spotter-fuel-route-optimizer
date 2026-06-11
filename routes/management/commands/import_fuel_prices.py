from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from routes.services.fuel_import_service import import_fuel_prices


class Command(BaseCommand):
    help = "Import and clean fuel price data from the assessment CSV."

    def add_arguments(self, parser):
        parser.add_argument(
            "csv_path",
            nargs="?",
            default="data/fuel-prices-for-be-assessment.csv",
            help="Path to the fuel price CSV file.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"])
        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        stats = import_fuel_prices(csv_path)
        self.stdout.write(self.style.SUCCESS("Fuel price import complete."))
        self.stdout.write(f"Total rows: {stats.total_rows}")
        self.stdout.write(f"USA rows: {stats.usa_rows}")
        self.stdout.write(f"Skipped rows: {stats.skipped_rows}")
        self.stdout.write(f"Unique stations imported/updated: {stats.imported_or_updated}")
