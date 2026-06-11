from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework import status
from rest_framework.test import APITestCase

from routes.serializers import RouteOptimizeRequestSerializer
from routes.services.routing_service import RoutingServiceError


API_URL = "/api/v1/routes/optimize/"


class RouteOptimizeRequestSerializerTests(SimpleTestCase):
    def test_normalizes_trailing_us_country_token(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": "Nashville, TN, USA",
            "finish_location": "Louisville, KY, USA",
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["start_location"], "Nashville, TN")
        self.assertEqual(serializer.validated_data["finish_location"], "Louisville, KY")
        
    def test_rejects_non_hardcoded_country_style_locations(self):
        for location in [
            "Buenos Aires, Argentina",
            "Amsterdam, Netherlands",
            "Cairo, Egypt",
            "Bangkok, Thailand",
        ]:
            serializer = RouteOptimizeRequestSerializer(data={
                "start_location": location,
                "finish_location": "Dallas, TX",
            })

            self.assertFalse(serializer.is_valid())
            self.assertIn("start_location", serializer.errors)
            
    def test_accepts_valid_us_locations(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": "Chicago, IL",
            "finish_location": "Dallas, TX",
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_rejects_non_us_country(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": "London, UK",
            "finish_location": "Dallas, TX",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("start_location", serializer.errors)

    def test_rejects_missing_start_location(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "finish_location": "Dallas, TX",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("start_location", serializer.errors)

    def test_rejects_missing_finish_location(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": "Chicago, IL",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("finish_location", serializer.errors)

    def test_rejects_number_input(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": 12345,
            "finish_location": "Dallas, TX",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("start_location", serializer.errors)

    def test_rejects_same_start_and_finish(self):
        serializer = RouteOptimizeRequestSerializer(data={
            "start_location": "Dallas, TX",
            "finish_location": "Dallas, TX",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("non_field_errors", serializer.errors)


class RouteOptimizeAPITests(APITestCase):
    def test_api_rejects_non_us_location(self):
        response = self.client.post(API_URL, {
            "start_location": "London, UK",
            "finish_location": "Dallas, TX",
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start_location", response.data)

    def test_api_rejects_random_location_with_400(self):
        with patch("routes.views.OpenRouteServiceClient") as mock_client_class:
            mock_client = mock_client_class.return_value
            mock_client.get_route.side_effect = RoutingServiceError(
                "Could not geocode location inside the USA: asdfghjkl qwerty"
            )

            response = self.client.post(API_URL, {
                "start_location": "asdfghjkl qwerty",
                "finish_location": "Dallas, TX",
            }, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Could not geocode location inside the USA", response.data["detail"])

    def test_api_normalizes_us_country_suffix_before_routing(self):
        fake_route_result = SimpleNamespace(
            route_geojson={
                "type": "FeatureCollection",
                "features": []
            },
            total_distance_miles=169.3,
            api_call_count=1,
            from_cache=False,
        )

        expected_payload = {
            "start_location": "Nashville, TN",
            "finish_location": "Louisville, KY",
            "total_distance_miles": 169.3,
            "vehicle": {
                "max_range_miles": 500,
                "mpg": 10,
                "assumed_tank_capacity_gallons": 50,
            },
            "fuel_stops": [],
            "estimated_total_fuel_cost": 0,
            "map": {
                "provider": "openrouteservice",
                "format": "GeoJSON",
                "route_geojson": fake_route_result.route_geojson,
            },
        }

        with patch("routes.views.OpenRouteServiceClient") as mock_client_class, \
             patch("routes.views.route_coordinates_from_geojson", return_value=[(-86.0, 36.0), (-85.0, 38.0)]), \
             patch("routes.views.match_stations_to_route", return_value=[]), \
             patch("routes.views.fallback_state_candidates", return_value=[]), \
             patch("routes.views.choose_fuel_stops", return_value=([], [])), \
             patch("routes.views.build_route_response", return_value=expected_payload), \
             patch("routes.views.total_fuel_cost", return_value=0):

            mock_client = mock_client_class.return_value
            mock_client.get_route.return_value = fake_route_result

            response = self.client.post(API_URL, {
                "start_location": "Nashville, TN, USA",
                "finish_location": "Louisville, KY, USA",
            }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_client.get_route.assert_called_once_with("Nashville, TN", "Louisville, KY")

    def test_api_success_response_without_calling_real_routing_api(self):

        fake_route_result = SimpleNamespace(
            route_geojson={
                "type": "FeatureCollection",
                "features": []
            },
            total_distance_miles=971.19,
            api_call_count=1,
            from_cache=False,
        )

        expected_payload = {
            "start_location": "Chicago, IL",
            "finish_location": "Dallas, TX",
            "total_distance_miles": 971.19,
            "vehicle": {
                "max_range_miles": 500,
                "mpg": 10,
                "assumed_tank_capacity_gallons": 50,
            },
            "fuel_stops": [
                {
                    "name": "Test Fuel Stop",
                    "price_per_gallon": 2.99,
                    "distance_from_route_miles": 1.2,
                }
            ],
            "estimated_total_fuel_cost": 265.09,
            "map": {
                "provider": "openrouteservice",
                "format": "GeoJSON",
                "route_geojson": fake_route_result.route_geojson,
            },
        }

        with patch("routes.views.OpenRouteServiceClient") as mock_client_class, \
             patch("routes.views.route_coordinates_from_geojson", return_value=[(-87.0, 41.0), (-96.0, 32.0)]), \
             patch("routes.views.match_stations_to_route", return_value=[{"station": "candidate"}]), \
             patch("routes.views.choose_fuel_stops", return_value=(["purchase"], [])), \
             patch("routes.views.build_route_response", return_value=expected_payload), \
             patch("routes.views.total_fuel_cost", return_value=265.09):

            mock_client = mock_client_class.return_value
            mock_client.get_route.return_value = fake_route_result

            response = self.client.post(API_URL, {
                "start_location": "Chicago, IL",
                "finish_location": "Dallas, TX",
            }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_client.get_route.assert_called_once_with("Chicago, IL", "Dallas, TX")
        self.assertEqual(response.data["start_location"], "Chicago, IL")
        self.assertEqual(response.data["finish_location"], "Dallas, TX")
        self.assertEqual(response.data["estimated_total_fuel_cost"], 265.09)
        self.assertIn("fuel_stops", response.data)
        self.assertIn("map", response.data)