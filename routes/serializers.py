from rest_framework import serializers

from .services.constants import CANADIAN_PROVINCES, US_STATES


class StrictCharField(serializers.CharField):
    default_error_messages = {
        "invalid": "Not a valid string."
    }

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


US_STATE_NAMES = {
    "ALABAMA",
    "ALASKA",
    "ARIZONA",
    "ARKANSAS",
    "CALIFORNIA",
    "COLORADO",
    "CONNECTICUT",
    "DELAWARE",
    "FLORIDA",
    "GEORGIA",
    "HAWAII",
    "IDAHO",
    "ILLINOIS",
    "INDIANA",
    "IOWA",
    "KANSAS",
    "KENTUCKY",
    "LOUISIANA",
    "MAINE",
    "MARYLAND",
    "MASSACHUSETTS",
    "MICHIGAN",
    "MINNESOTA",
    "MISSISSIPPI",
    "MISSOURI",
    "MONTANA",
    "NEBRASKA",
    "NEVADA",
    "NEW HAMPSHIRE",
    "NEW JERSEY",
    "NEW MEXICO",
    "NEW YORK",
    "NORTH CAROLINA",
    "NORTH DAKOTA",
    "OHIO",
    "OKLAHOMA",
    "OREGON",
    "PENNSYLVANIA",
    "RHODE ISLAND",
    "SOUTH CAROLINA",
    "SOUTH DAKOTA",
    "TENNESSEE",
    "TEXAS",
    "UTAH",
    "VERMONT",
    "VIRGINIA",
    "WASHINGTON",
    "WEST VIRGINIA",
    "WISCONSIN",
    "WYOMING",
    "DISTRICT OF COLUMBIA",
}

VALID_US_COUNTRY_TOKENS = {
    "US",
    "USA",
    "U.S.",
    "U.S.A.",
    "UNITED STATES",
    "UNITED STATES OF AMERICA",
}

NON_US_COUNTRY_TOKENS = {
    "UK",
    "UNITED KINGDOM",
    "ENGLAND",
    "SCOTLAND",
    "WALES",
    "CANADA",
    "MEXICO",
    "PAKISTAN",
    "INDIA",
    "CHINA",
    "GERMANY",
    "FRANCE",
    "SPAIN",
    "ITALY",
    "AUSTRALIA",
    "UAE",
    "DUBAI",
    "JAPAN",
    "BRAZIL",
    "SOUTH KOREA",
}


class RouteOptimizeRequestSerializer(serializers.Serializer):
    start_location = StrictCharField(max_length=255, trim_whitespace=True)
    finish_location = StrictCharField(max_length=255, trim_whitespace=True)

    def _validate_us_location_text(self, value: str, field_name: str) -> str:
        cleaned = value.strip()
        upper_value = cleaned.upper()
        raw_comma_parts = [part.strip() for part in cleaned.split(",") if part.strip()]
        comma_parts = [part.upper() for part in raw_comma_parts]

        for token in NON_US_COUNTRY_TOKENS:
            if token in comma_parts or upper_value.endswith(f", {token}"):
                raise serializers.ValidationError({
                    field_name: "Location must be within the USA. Non-USA countries are not supported."
                })

        if len(comma_parts) >= 2 and comma_parts[-1] in VALID_US_COUNTRY_TOKENS:
            cleaned = ", ".join(raw_comma_parts[:-1])
            raw_comma_parts = [part.strip() for part in cleaned.split(",") if part.strip()]
            comma_parts = [part.upper() for part in raw_comma_parts]

        if len(comma_parts) >= 2:
            last_part = comma_parts[-1]

            if last_part in CANADIAN_PROVINCES:
                raise serializers.ValidationError({
                    field_name: "Location must be within the USA. Canadian provinces are not supported."
                })

            if (
                last_part not in US_STATES
                and last_part not in US_STATE_NAMES
                and last_part not in VALID_US_COUNTRY_TOKENS
            ):
                raise serializers.ValidationError({
                    field_name: "Location must be within the USA. Please use a valid US city/state or US location."
                })

        return cleaned

    def validate(self, attrs):
        start = self._validate_us_location_text(attrs["start_location"], "start_location")
        finish = self._validate_us_location_text(attrs["finish_location"], "finish_location")

        if start.lower() == finish.lower():
            raise serializers.ValidationError("Start and finish locations must be different.")

        attrs["start_location"] = start
        attrs["finish_location"] = finish
        return attrs