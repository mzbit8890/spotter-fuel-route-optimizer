from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict

import pandas as pd
from django.db import transaction

from routes.models import FuelStation
from .constants import US_STATES

REQUIRED_COLUMNS = [
    "OPIS Truckstop ID",
    "Truckstop Name",
    "Address",
    "City",
    "State",
    "Rack ID",
    "Retail Price",
]


@dataclass
class ImportStats:
    total_rows: int = 0
    usa_rows: int = 0
    skipped_rows: int = 0
    imported_or_updated: int = 0
    unique_stations: int = 0


def _clean_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _decimal(value) -> Decimal | None:
    try:
        return Decimal(str(value)).quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError, TypeError):
        return None


def build_clean_station_records(csv_path: str | Path) -> tuple[list[dict], ImportStats]:
    csv_path = Path(csv_path)
    df = pd.read_csv(csv_path)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    stats = ImportStats(total_rows=len(df))
    records_by_id: Dict[int, dict] = {}

    for row in df.to_dict("records"):
        state = _clean_text(row["State"]).upper()
        if state not in US_STATES:
            stats.skipped_rows += 1
            continue

        stats.usa_rows += 1
        price = _decimal(row["Retail Price"])
        if price is None:
            stats.skipped_rows += 1
            continue

        try:
            opis_id = int(row["OPIS Truckstop ID"])
        except (ValueError, TypeError):
            stats.skipped_rows += 1
            continue

        record = {
            "opis_truckstop_id": opis_id,
            "name": _clean_text(row["Truckstop Name"]),
            "address": _clean_text(row["Address"]),
            "city": _clean_text(row["City"]).title(),
            "state": state,
            "rack_id": int(row["Rack ID"]) if str(row["Rack ID"]).strip() else None,
            "retail_price": price,
            "source_file": csv_path.name,
        }

        # The file contains repeated OPIS IDs. Keep the cheapest record because the task prioritizes cost-effectiveness.
        existing = records_by_id.get(opis_id)
        if existing is None or record["retail_price"] < existing["retail_price"]:
            records_by_id[opis_id] = record

    records = list(records_by_id.values())
    stats.unique_stations = len(records)
    return records, stats


@transaction.atomic
def import_fuel_prices(csv_path: str | Path) -> ImportStats:
    records, stats = build_clean_station_records(csv_path)

    for record in records:
        FuelStation.objects.update_or_create(
            opis_truckstop_id=record["opis_truckstop_id"],
            defaults=record,
        )
        stats.imported_or_updated += 1

    return stats
