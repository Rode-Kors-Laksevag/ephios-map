from datetime import UTC, datetime
from types import SimpleNamespace
from unittest import mock

import pytest
from django.apps import apps
from django.contrib.staticfiles import finders
from django.test import Client, override_settings
from django.urls import reverse

from ephios.core.forms.users import GroupForm
from ephios.core.models import UserProfile
from ephios.core.plugins import get_all_plugins
from ephios.core.signals import register_group_permission_fields
from ephios_map.config import (
    DEFAULT_MAP_CENTER,
    DEFAULT_MAP_TILE_ATTRIBUTION,
    DEFAULT_MAP_TILE_URL,
    DEFAULT_MAP_ZOOM,
    get_vehicles_models,
    is_vehicles_enabled,
    map_default_center,
    map_default_zoom,
    map_tile_attribution,
    map_tile_origin,
    map_tile_url,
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


def test_default_and_custom_map_config_and_csp_origin():
    assert map_tile_url() == DEFAULT_MAP_TILE_URL
    assert map_tile_attribution() == DEFAULT_MAP_TILE_ATTRIBUTION
    assert map_default_center() == DEFAULT_MAP_CENTER
    assert map_default_zoom() == DEFAULT_MAP_ZOOM
    assert map_tile_origin() == "https://tile.openstreetmap.org"

    with override_settings(
        EPHIOS_MAP_TILE_URL="https://tiles.example.org:8443/topo/{z}/{x}/{y}.png",
        EPHIOS_MAP_TILE_ATTRIBUTION="© Example",
        EPHIOS_MAP_DEFAULT_CENTER=(52.52, 13.405),
        EPHIOS_MAP_DEFAULT_ZOOM=9,
    ):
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
