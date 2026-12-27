from datetime import UTC, datetime
from types import SimpleNamespace
from unittest import mock

import pytest
from django.apps import apps
from django.contrib.staticfiles import finders
from django.test import Client
from django.urls import reverse
from dynamic_preferences.registries import global_preferences_registry

from ephios.core.forms.users import GroupForm
from ephios.core.models import UserProfile
from ephios.core.plugins import get_all_plugins
from ephios.core.signals import register_group_permission_fields
from ephios_map.config import (
    geozone,
    get_vehicles_models,
    is_vehicles_enabled,
    map_default_center,
    map_default_zoom,
    map_sea_tile_url,
    map_tile_attribution,
    map_tile_origin,
    map_tile_url,
)
from ephios_map.dynamic_preferences_registry import (
    DEFAULT_MAP_LATITUDE,
    DEFAULT_MAP_LONGITUDE,
    DEFAULT_MAP_TILE_ATTRIBUTION,
    DEFAULT_MAP_TILE_URL,
    DEFAULT_MAP_ZOOM,
    DEFAULT_SEA_TILE_URL,
)
from ephios_map.views import moment, point
from tests.conftest import enabled_plugins


def test_plugin_is_registered_with_expected_metadata():
    plugins = {plugin.module: plugin for plugin in get_all_plugins()}
    assert "ephios_map" in plugins
    assert plugins["ephios_map"].app.label == "map"


def test_leaflet_and_map_static_assets_are_bundled():
    expected_assets = [
        "map/map.css",
        "map/map.js",
        "map/leaflet/leaflet.css",
        "map/leaflet/leaflet.js",
        "map/leaflet/images/layers.png",
        "map/leaflet/images/layers-2x.png",
        "map/leaflet/images/marker-icon.png",
        "map/leaflet/images/marker-icon-2x.png",
        "map/leaflet/images/marker-shadow.png",
    ]
    for asset in expected_assets:
        assert finders.find(asset) is not None, f"Missing static asset: {asset}"


@pytest.mark.django_db
def test_default_and_custom_map_preferences_and_csp_origin():
    assert map_tile_url() == DEFAULT_MAP_TILE_URL
    assert map_tile_attribution() == DEFAULT_MAP_TILE_ATTRIBUTION
    assert map_sea_tile_url() == DEFAULT_SEA_TILE_URL
    assert map_default_center() == (DEFAULT_MAP_LATITUDE, DEFAULT_MAP_LONGITUDE)
    assert map_default_zoom() == DEFAULT_MAP_ZOOM
    assert map_tile_origin() == "https://tile.openstreetmap.org"
    assert geozone() is None

    preferences = global_preferences_registry.manager()
    preferences["map__tile_url"] = "https://tiles.example.org:8443/topo/{z}/{x}/{y}.png"
    preferences["map__tile_attribution"] = "© Example"
    preferences["map__default_latitude"] = 52.52
    preferences["map__default_longitude"] = 13.405
    preferences["map__default_zoom"] = 9

    assert map_tile_url() == "https://tiles.example.org:8443/topo/{z}/{x}/{y}.png"
    assert map_tile_attribution() == "© Example"
    assert map_default_center() == (52.52, 13.405)
    assert map_default_zoom() == 9
    assert map_tile_origin() == "https://tiles.example.org:8443"

    assert (
        map_tile_origin("https://{s}.tile.example.org/{z}/{x}/{y}.png")
        == "https://*.tile.example.org"
    )
    assert map_tile_origin("/tiles/{z}/{x}/{y}.png") == ""


@pytest.mark.django_db
def test_map_settings_view_and_settings_section_standalone():
    regular = UserProfile.objects.create(email="regular@example.test", display_name="Regular")
    staff = UserProfile.objects.create(
        email="staff@example.test", display_name="Staff", is_staff=True
    )
    client = Client()
    settings_url = reverse("map:settings")

    with enabled_plugins("ephios_map"):
        # Anonymous users are redirected to login.
        assert client.get(settings_url).status_code == 302

        # Non-staff users cannot access map settings and do not see the settings section link.
        client.force_login(regular)
        assert client.get(settings_url).status_code == 403
        personal_settings = client.get(reverse("core:settings_personal_data"))
        assert personal_settings.status_code == 200
        assert settings_url.encode() not in personal_settings.content

        # Staff users see the Map section in Settings -> Management and can load the form.
        client.force_login(staff)
        instance_settings = client.get(reverse("core:settings_instance"))
        assert instance_settings.status_code == 200
        assert settings_url.encode() in instance_settings.content

        response = client.get(settings_url)
        assert response.status_code == 200
        for field_name in (
            "map__tile_url",
            "map__tile_attribution",
            "map__sea_tile_url",
            "map__default_latitude",
            "map__default_longitude",
            "map__default_zoom",
            "map__geozone_latitude",
            "map__geozone_longitude",
            "map__geozone_radius_meters",
        ):
            assert f'name="{field_name}"'.encode() in response.content

        # Staff can update preferences via the stock settings form.
        post_response = client.post(
            settings_url,
            {
                "map__tile_url": (
                    "https://cache.kartverket.no/v1/wmts/1.0.0/topo/default/webmercator/{z}/{y}/{x}.png"
                ),
                "map__tile_attribution": "© Kartverket",
                "map__sea_tile_url": "https://sea.example.org/{z}/{x}/{y}.png",
                "map__default_latitude": "59.9139",
                "map__default_longitude": "10.7522",
                "map__default_zoom": "10",
                "map__geozone_latitude": "60.387",
                "map__geozone_longitude": "5.298",
                "map__geozone_radius_meters": "500",
            },
        )
        assert post_response.status_code == 302
        assert post_response["Location"] == settings_url

        preferences = global_preferences_registry.manager()
        assert (
            preferences["map__tile_url"]
            == "https://cache.kartverket.no/v1/wmts/1.0.0/topo/default/webmercator/{z}/{y}/{x}.png"
        )
        assert preferences["map__tile_attribution"] == "© Kartverket"
        assert map_sea_tile_url() == "https://sea.example.org/{z}/{x}/{y}.png"
        assert preferences["map__default_latitude"] == 59.9139
        assert preferences["map__default_longitude"] == 10.7522
        assert preferences["map__default_zoom"] == 10
        assert preferences["map__geozone_latitude"] == "60.387"
        assert preferences["map__geozone_longitude"] == "5.298"
        assert preferences["map__geozone_radius_meters"] == 500
        assert geozone() is not None
        assert map_default_center() == (59.9139, 10.7522)
        assert map_default_zoom() == 10

        # Out-of-range latitude, zoom, or geozone coordinate fails validation cleanly.
        invalid_response = client.post(
            settings_url,
            {
                "map__tile_url": "https://tiles.example.org/{z}/{x}/{y}.png",
                "map__tile_attribution": "",
                "map__sea_tile_url": "",
                "map__default_latitude": "999",
                "map__default_longitude": "10.0",
                "map__default_zoom": "25",
                "map__geozone_latitude": "999",
                "map__geozone_longitude": "5.298",
                "map__geozone_radius_meters": "300",
            },
        )
        assert invalid_response.status_code == 200
        assert map_default_zoom() == 10
        assert preferences["map__geozone_latitude"] == "60.387"


def test_moment_and_point_helpers():
    fallback = datetime(2026, 1, 1, tzinfo=UTC)
    assert moment("0", fallback) == datetime(1970, 1, 1, tzinfo=UTC)
    assert moment("invalid", fallback) == fallback
    assert moment(None, fallback) == fallback

    assert point(None) is None
    reading = SimpleNamespace(
        latitude=52.52,
        longitude=13.405,
        recorded_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
    )
    assert point(reading) == [52.52, 13.405, round(reading.recorded_at.timestamp() * 1000)]


@pytest.mark.django_db
def test_graceful_behavior_without_vehicles_enabled():
    user = UserProfile.objects.create(
        email="admin@example.test", display_name="Admin", is_staff=True, is_superuser=True
    )
    client = Client()

    with enabled_plugins("ephios_map"):
        assert is_vehicles_enabled() is False
        assert get_vehicles_models() is None

        # Anonymous requests return clean 404.
        assert client.get(reverse("map:map")).status_code == 404
        assert client.get(reverse("map:positions")).status_code == 404

        # Authenticated superuser also gets 404, no nav link, and no group permission field.
        client.force_login(user)
        assert client.get(reverse("map:map")).status_code == 404
        assert client.get(reverse("map:positions")).status_code == 404

        home = client.get("/")
        assert home.status_code == 200
        assert reverse("map:map").encode() not in home.content

        fields = [
            key
            for _, entries in register_group_permission_fields.send(sender=None)
            for key, _ in entries
        ]
        assert "vehicle_position_view" not in fields

        group_add = client.get(reverse("core:group_add"))
        assert group_add.status_code == 200
        assert b'name="vehicle_position_view"' not in group_add.content
        if not apps.is_installed("ephios_vehicles"):
            assert "vehicle_position_view" not in GroupForm().fields


@pytest.mark.django_db
def test_graceful_behavior_when_vehicles_app_not_installed():
    user = UserProfile.objects.create(
        email="solo@example.test", display_name="Solo", is_staff=True, is_superuser=True
    )
    client = Client()
    client.force_login(user)

    with enabled_plugins("ephios_map"):
        if apps.is_installed("ephios_vehicles"):
            patcher = mock.patch("ephios_map.config.apps.is_installed", return_value=False)
        else:
            patcher = mock.MagicMock()
        with patcher:
            assert is_vehicles_enabled() is False
            assert get_vehicles_models() is None
            assert client.get(reverse("map:map")).status_code == 404
            assert client.get(reverse("map:positions")).status_code == 404


@pytest.mark.django_db
def test_graceful_behavior_when_map_plugin_disabled():
    user = UserProfile.objects.create(
        email="disabled@example.test", display_name="Disabled", is_staff=True, is_superuser=True
    )
    client = Client()
    client.force_login(user)

    with enabled_plugins():
        assert client.get(reverse("map:map")).status_code == 404
        assert client.get(reverse("map:positions")).status_code == 404
        home = client.get("/")
        assert home.status_code == 200
        assert reverse("map:map").encode() not in home.content
        instance_settings = client.get(reverse("core:settings_instance"))
        assert instance_settings.status_code == 200
        assert reverse("map:settings").encode() not in instance_settings.content
