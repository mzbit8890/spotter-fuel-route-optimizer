from django.urls import path
from .views import RouteOptimizeAPIView

urlpatterns = [
    path("routes/optimize/", RouteOptimizeAPIView.as_view(), name="route-optimize"),
]
