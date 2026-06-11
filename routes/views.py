import time

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RouteRequestLog
from .serializers import RouteOptimizeRequestSerializer
from .services.geospatial import route_coordinates_from_geojson
from .services.optimizer import choose_fuel_stops, total_fuel_cost
from .services.response_builder import build_route_response
from .services.route_matcher import fallback_state_candidates, match_stations_to_route
from .services.routing_service import OpenRouteServiceClient, RoutingServiceError


class RouteOptimizeAPIView(APIView):
    """POST /api/v1/routes/optimize/"""

    def post(self, request):
        started_at = time.perf_counter()
        serializer = RouteOptimizeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        start_location = serializer.validated_data["start_location"]
        finish_location = serializer.validated_data["finish_location"]

        try:
            routing_client = OpenRouteServiceClient()
            route_result = routing_client.get_route(start_location, finish_location)
            route_points = route_coordinates_from_geojson(route_result.route_geojson)

            candidates = match_stations_to_route(route_points)
            warnings = []
            if not candidates:
                candidates = fallback_state_candidates(route_points)
                warnings.append(
                    "No geocoded stations were found near the route, so the API used state-level fallback candidates. "
                    "For exact station-level matching, run `python manage.py geocode_fuel_stations --states <route states>`."
                )

            purchases, optimizer_warnings = choose_fuel_stops(
                candidates=candidates,
                total_distance_miles=route_result.total_distance_miles,
            )
            warnings.extend(optimizer_warnings)

            response_time_ms = int((time.perf_counter() - started_at) * 1000)
            payload = build_route_response(route_result, purchases, warnings, response_time_ms)

            RouteRequestLog.objects.create(
                start_location=start_location,
                finish_location=finish_location,
                total_distance_miles=round(route_result.total_distance_miles, 2),
                estimated_total_fuel_cost=total_fuel_cost(purchases),
                fuel_stop_count=len(purchases),
                external_api_call_count=route_result.api_call_count,
                response_time_ms=response_time_ms,
                was_route_cached=route_result.from_cache,
            )
            return Response(payload, status=status.HTTP_200_OK)

        except RoutingServiceError as exc:
            error_message = str(exc)
            lower_message = error_message.lower()

            is_bad_user_location = (
                "could not geocode" in lower_message
                or "location" in lower_message and "usa" in lower_message
                or "no route found" in lower_message
            )

            return Response(
                {"detail": error_message},
                status=status.HTTP_400_BAD_REQUEST if is_bad_user_location else status.HTTP_502_BAD_GATEWAY,
            )
