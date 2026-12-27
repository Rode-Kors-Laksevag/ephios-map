from django.urls import path

from ephios_map.views import MapPositionsView, MapSettingsView, MapView

app_name = "map"
urlpatterns = [
    path("map/", MapView.as_view(), name="map"),
    path("map/positions/", MapPositionsView.as_view(), name="positions"),
    path("map/settings/", MapSettingsView.as_view(), name="settings"),
]
