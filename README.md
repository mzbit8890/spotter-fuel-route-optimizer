# Fuel Route Optimizer API

A Django REST API that optimizes fuel stops along a USA driving route using the provided fuel price dataset.

The API accepts a start and finish location, gets a driving route, matches fuel stations near the route, selects cost-effective stops while respecting a 500-mile vehicle range, and returns estimated fuel spend assuming 10 miles per gallon.

## Features

* Accepts start and finish locations inside the USA
* Returns route/map data as GeoJSON
* Uses the provided fuel price CSV as the source of fuel prices
* Imports fuel data into PostgreSQL instead of reading the CSV during API requests
* Selects fuel stops from the imported station data
* Respects a 500-mile vehicle range
* Calculates fuel cost using 10 MPG
* Caches geocoding and route responses to reduce external API calls
* Returns performance metadata, including external API call count and cache status

## Tech Stack

* Python 3.13
* Django 6.0.6
* Django REST Framework
* PostgreSQL
* Docker Compose
* OpenRouteService for geocoding and routing
* Pandas for CSV import
* Pytest / Django test runner

## Why PostgreSQL

The assessment focuses on backend API design, data modeling, SQL, performance, and algorithmic logic.

Fuel prices are imported once into PostgreSQL and queried from the database during API requests. This avoids reading the CSV on every request and keeps the route optimization flow faster and easier to reason about.

## Setup

### 1. Create environment file

```bash
cp .env.example .env
```

Update `.env` with your OpenRouteService API key:

```env
ORS_API_KEY=your-openrouteservice-api-key
ORS_BASE_URL=https://api.openrouteservice.org
```

Do not commit or share the real `.env` file.

### 2. Start the project

```bash
docker compose up --build -d
```

Check containers:

```bash
docker compose ps
```

The API runs at:

```text
http://localhost:8000
```

Health check:

```bash
curl http://localhost:8000/health/
```

Expected response:

```json
{
  "status": "ok",
  "service": "spotter-fuel-route-optimizer"
}
```

### 3. Run migrations

```bash
docker compose exec web python manage.py migrate
```

## Import Fuel Price Data

The provided CSV contains station and fuel price data, including:

* OPIS Truckstop ID
* Truckstop Name
* Address
* City
* State
* Rack ID
* Retail Price

Import the CSV into PostgreSQL:

```bash
docker compose exec web python manage.py import_fuel_prices data/fuel-prices-for-be-assessment.csv
```

Expected output is similar to:

```text
Fuel price import complete.
Total rows: 8151
USA rows: 7531
Skipped rows: 620
Unique stations imported/updated: 6626
```

The import process cleans the provided CSV before saving stations to PostgreSQL:

* trims extra spaces from text fields,
* skips non-USA states/provinces,
* skips rows with invalid or missing prices,
* deduplicates repeated OPIS Truckstop IDs,
* keeps the cheapest record when duplicate OPIS IDs exist,
* stores the cleaned station data in PostgreSQL so the API does not read the CSV during route requests.

## Verify Imported Data

Run this command to check station count, duplicate OPIS IDs, extra spaces, and invalid states:

```bash
docker compose exec web python manage.py shell -c "from collections import Counter; from routes.models import FuelStation; US=set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split()); rows=list(FuelStation.objects.values('opis_truckstop_id','name','address','city','state')); ids=[r['opis_truckstop_id'] for r in rows]; print('stations:', len(rows)); print('duplicate_opis_ids:', sum(1 for _,c in Counter(ids).items() if c>1)); print('rows_with_extra_spaces:', sum(1 for r in rows if any((r[f] or '') != (r[f] or '').strip() for f in ['name','address','city','state']))); print('invalid_states:', sorted(set(r['state'] for r in rows if r['state'] not in US)))"
```

Expected:

```text
stations: 6626
duplicate_opis_ids: 0
rows_with_extra_spaces: 0
invalid_states: []
```

## Station Geocoding

The fuel price CSV does not include latitude/longitude, so station geocoding is handled separately through a management command.

For the main demo route, Chicago, IL to Dallas, TX, geocode the route corridor states:

```bash
docker compose exec web python manage.py geocode_fuel_stations --states IL,MO,AR,TX --limit 500 --cheapest-first
```

Expected:

```text
Done. Success: 500, Failed: 0
```

This keeps geocoding controlled and avoids geocoding thousands of stations during an API request.

To check how many stations have coordinates:

```bash
docker compose exec web python manage.py shell -c "from routes.models import FuelStation; print('stations:', FuelStation.objects.count()); print('geocoded:', FuelStation.objects.filter(latitude__isnull=False, longitude__isnull=False).count())"
```

## API Usage

### Optimize Route

```http
POST /api/v1/routes/optimize/
Content-Type: application/json
```

Local URL:

```text
http://localhost:8000/api/v1/routes/optimize/
```

Example request:

```json
{
  "start_location": "Chicago, IL",
  "finish_location": "Dallas, TX"
}
```

Example response shape:
The response below is shortened for readability. The full response may include multiple fuel stops and a complete GeoJSON route.

```json
{
  "start_location": "Chicago, IL",
  "finish_location": "Dallas, TX",
  "total_distance_miles": 971.19,
  "vehicle": {
    "max_range_miles": 500,
    "mpg": 10,
    "assumed_tank_capacity_gallons": 50
  },
  "fuel_stops": [
    {
      "opis_truckstop_id": 72592,
      "name": "QUIKTRIP #7191",
      "address": "US-45 & I-57",
      "city": "Effingham",
      "state": "IL",
      "price_per_gallon": 2.999,
      "latitude": 39.118898,
      "longitude": -88.554194,
      "location_precision": "exact",
      "distance_from_start_miles": 211.61,
      "distance_from_route_miles": 0.79,
      "miles_to_next_stop_or_finish": 368.06,
      "gallons_to_next_stop_or_finish": 36.81,
      "estimated_cost_to_next_stop_or_finish": 110.38
    }
  ],
  "estimated_total_fuel_cost": 227.8,
  "map": {
    "provider": "openrouteservice",
    "format": "GeoJSON",
    "route_geojson": {}
  },
  "performance": {
    "response_time_ms": 850,
    "external_api_call_count": 3,
    "route_cache_hit": false,
    "note": "Fuel prices are read from PostgreSQL, not from the CSV during API requests."
  },
  "warnings": []
}
```

The actual `route_geojson` object is much larger and contains the full route geometry.

## Validation and Error Handling

The API validates input before running route optimization or calling the external routing provider.

Handled cases include:

* missing `start_location` or `finish_location`
* non-string values, such as numbers
* blank values and valid values with extra spaces
* same start and finish location
* non-USA country inputs, such as `London, UK`
* Canadian provinces, such as `Toronto, ON`
* invalid state codes, such as `Chicago, ZZ`
* country-style inputs that are not valid USA locations, such as `Amsterdam, Netherlands`
* locations that cannot be geocoded inside the USA

Input values are trimmed before processing, so valid locations with extra spaces can still be normalized.

Example valid input with extra spacing:

```json
{
  "start_location": "  Chicago, IL  ",
  "finish_location": "  Dallas, TX  "
}
```

Invalid requests return `400 Bad Request` with a clear error message.

Valid USA request:

```json
{
  "start_location": "Chicago, IL",
  "finish_location": "Dallas, TX"
}
```

Valid USA request with country suffix:

```json
{
  "start_location": "Nashville, TN, USA",
  "finish_location": "Louisville, KY, USA"
}
```

This is normalized internally to:

```text
Nashville, TN
Louisville, KY
```

Invalid examples return `400 Bad Request`:

```json
{
  "start_location": "London, UK",
  "finish_location": "Dallas, TX"
}
```

```json
{
  "start_location": "Toronto, ON",
  "finish_location": "Dallas, TX"
}
```

```json
{
  "start_location": 12345,
  "finish_location": "Dallas, TX"
}
```

```json
{
  "start_location": "Dallas, TX",
  "finish_location": "Dallas, TX"
}
```

## External API Call Strategy

For a fresh route request, the backend makes at most three external calls:

1. geocode start location,
2. geocode finish location,
3. fetch one driving route.

Geocode and route results are cached in PostgreSQL. A repeated route request should use cached data and make zero external API calls.

After sending a request, verify the latest request log:

```bash
docker compose exec web python manage.py shell -c "from routes.models import RouteRequestLog; print(RouteRequestLog.objects.order_by('-id').values('start_location','finish_location','external_api_call_count','was_route_cached','response_time_ms').first())"
```

For a fresh request:

```text
external_api_call_count: 1, 2, or 3
was_route_cached: False
```

For a repeated cached request:

```text
external_api_call_count: 0
was_route_cached: True
```

Check if Chicago to Dallas is already cached:

```bash
docker compose exec web python manage.py shell -c "from routes.models import RouteCache; print(RouteCache.objects.filter(start_location='Chicago, IL', finish_location='Dallas, TX').exists())"
```

Expected after one successful request:

```text
True
```

## Algorithm Overview

The route optimization flow is:

1. Validate the request body.
2. Geocode the start and finish locations.
3. Request one driving route from OpenRouteService.
4. Convert route GeoJSON into route points.
5. Identify route corridor states using approximate state bounds.
6. Query nearby candidate fuel stations from PostgreSQL.
7. Match stations to the route corridor.
8. Select reachable fuel stops while keeping each leg within 500 miles where possible.
9. Prefer lower-cost stations inside reachable route windows.
10. Calculate gallons and cost using 10 MPG.
11. Return route, fuel stops, total cost, warnings, and performance metadata.

Fuel calculation:

```text
gallons = miles_to_next_stop_or_finish / 10
cost = gallons * price_per_gallon
```

## Assumptions

* Start and finish locations must be inside the USA.
* Vehicle max range is 500 miles.
* Vehicle efficiency is 10 miles per gallon.
* Tank capacity is treated as 50 gallons.
* The vehicle can start the trip with fuel in the tank.
* Estimated spend is calculated for fuel purchases at the selected fuel stops along the route.
* Fuel prices come only from the provided assessment CSV.
* Exact station matching works best after station geocoding has been run for the route corridor states.
* If no exact geocoded stations are available near the route, the API can use a state-level fallback and returns a warning.

## Testing

Run Django tests:

```bash
docker compose exec web python manage.py test routes.tests -v 2
```

Run pytest:

```bash
docker compose exec web pytest -q
```

Tests cover:

* request validation,
* USA/non-USA location handling,
* invalid input types,
* same start/finish rejection,
* trailing USA suffix normalization,
* random invalid location handling,
* fuel import cleaning,
* non-USA row filtering,
* duplicate OPIS ID handling,
* optimizer range behavior,
* no-candidate warning behavior,
* routing request configuration,
* zero-distance route rejection.

## Local Verification Commands

These are safe to run without consuming external API quota:

```bash
docker compose ps
docker compose exec web python manage.py check
docker compose exec web python manage.py test routes.tests -v 2
docker compose exec web pytest -q
docker compose exec web python -m django --version
```

These database verification commands also do not call OpenRouteService:

```bash
docker compose exec web python manage.py shell -c "from routes.models import FuelStation; print('stations:', FuelStation.objects.count()); print('geocoded:', FuelStation.objects.filter(latitude__isnull=False, longitude__isnull=False).count())"
```

## External API Usage Notes

Station geocoding can consume external API quota:

```bash
docker compose exec web python manage.py geocode_fuel_stations --states IL,MO,AR,TX --limit 500 --cheapest-first
```

A successful uncached route request in Postman can also call OpenRouteService.

A repeated cached route request should use zero external API calls.

## Postman

A Postman collection is included:

```text
postman/Spotter-Fuel-Route-Optimizer.postman_collection.json
```

Recommended demo request:

```json
{
  "start_location": "Chicago, IL",
  "finish_location": "Dallas, TX"
}
```

## Design Tradeoffs

The fuel price CSV does not include station coordinates, so station geocoding is handled as a separate command instead of during route requests. This keeps the API response faster and helps control external API usage.

The route matcher uses a practical corridor-based approach rather than requiring PostGIS or additional spatial database extensions. PostgreSQL indexes, route caching, and focused station geocoding keep the API efficient while still showing the core optimization logic.

## Security Notes

Environment variables are loaded from `.env`. The real `.env` file should not be committed or shared.

Use `.env.example` as the template for required configuration values, including the OpenRouteService API key.
