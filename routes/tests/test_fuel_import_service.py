from pathlib import Path

from routes.services.fuel_import_service import build_clean_station_records


def test_fuel_import_cleans_and_filters_assessment_csv():
    csv_path = Path("data/fuel-prices-for-be-assessment.csv")
    records, stats = build_clean_station_records(csv_path)

    assert stats.total_rows == 8151
    assert stats.usa_rows > 7000
    assert stats.unique_stations > 6000
    assert all(record["state"] != "ON" for record in records)
    assert all(record["retail_price"] is not None for record in records)
