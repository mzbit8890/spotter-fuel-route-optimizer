from django.contrib import admin
from django.urls import include, path
from django.http import JsonResponse


def health_check(_request):
    return JsonResponse({"status": "ok", "service": "spotter-fuel-route-optimizer"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check),
    path("api/v1/", include("routes.urls")),
]
