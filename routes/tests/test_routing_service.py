from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from routes.services.routing_service import OpenRouteServiceClient, RoutingServiceError


class OpenRouteServiceClientTests(SimpleTestCase):
    def test_directions_request_includes_radiuses(self):
        fake_response = Mock()
        fake_response.status_code = 200
        fake_response.json.return_value = {
            "features": [
                {
                    "properties": {
                        "summary": {
                            "distance": 169.3
                        }
                    }
                }
            ]
        }

        client = OpenRouteServiceClient(api_key="test-key", base_url="https://api.test")

        with patch("routes.services.routing_service.requests.post", return_value=fake_response) as mock_post:
            client.directions_geojson(
                start_lat=36.1627,
                start_lon=-86.7816,
                finish_lat=38.2527,
                finish_lon=-85.7585,
            )

        request_json = mock_post.call_args.kwargs["json"]

        self.assertEqual(request_json["units"], "mi")
        self.assertEqual(request_json["radiuses"], [5000, 5000])

    def test_directions_rejects_zero_distance_route(self):
        fake_response = Mock()
        fake_response.status_code = 200
        fake_response.json.return_value = {
            "features": [
                {
                    "properties": {
                        "summary": {
                            "distance": 0.0
                        }
                    }
                }
            ]
        }

        client = OpenRouteServiceClient(api_key="test-key", base_url="https://api.test")

        with patch("routes.services.routing_service.requests.post", return_value=fake_response):
            with self.assertRaisesRegex(RoutingServiceError, "No route found"):
                client.directions_geojson(
                    start_lat=36.1627,
                    start_lon=-86.7816,
                    finish_lat=36.1627,
                    finish_lon=-86.7816,
                )