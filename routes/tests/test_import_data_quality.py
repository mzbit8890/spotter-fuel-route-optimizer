from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase

from routes.models import FuelStation


class FuelImportDataQualityTests(TestCase):
    def test_import_trims_text_fields_skips_non_us_and_deduplicates_opis_id(self):
        csv_content = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
1001,  Test Fuel Stop  ,  I-40 Exit 1  ,  Tulsa  , OK,307,3.250
1001,  Test Fuel Stop Duplicate  ,  I-40 Exit 1  ,  Tulsa  , OK,307,3.150
2002,  Canada Fuel Stop  ,  Some Road  ,  Toronto  , ON,307,2.990
"""

        with TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "fuel_test.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            output = StringIO()
            call_command("import_fuel_prices", str(csv_path), stdout=output)

        self.assertEqual(FuelStation.objects.count(), 1)

        station = FuelStation.objects.get(opis_truckstop_id=1001)

        self.assertEqual(station.name, station.name.strip())
        self.assertEqual(station.address, station.address.strip())
        self.assertEqual(station.city, station.city.strip())
        self.assertEqual(station.state, "OK")

        self.assertFalse(FuelStation.objects.filter(state="ON").exists())

    def test_import_does_not_create_duplicate_station_records(self):
        csv_content = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
3001,Station One,I-55 Exit 10,Springfield,IL,307,3.100
3001,Station One Updated,I-55 Exit 10,Springfield,IL,307,3.050
"""

        with TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "fuel_duplicate_test.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            output = StringIO()
            call_command("import_fuel_prices", str(csv_path), stdout=output)

        self.assertEqual(FuelStation.objects.filter(opis_truckstop_id=3001).count(), 1)