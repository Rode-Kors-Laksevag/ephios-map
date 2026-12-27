from math import cos, isfinite, radians
from urllib.parse import urlsplit

from django.apps import apps
from django.db.models import Q
from dynamic_preferences.exceptions import NotFoundInRegistry
from dynamic_preferences.registries import global_preferences_registry

from ephios.core.plugins import is_receiver_path_enabled
from ephios_map.dynamic_preferences_registry import (
    DEFAULT_GEOZONE_RADIUS_METERS,
    DEFAULT_SEA_TILE_URL,
)


def is_map_enabled():
    return is_receiver_path_enabled("ephios_map")


def is_vehicles_enabled():
    return apps.is_installed("ephios_vehicles") and is_receiver_path_enabled("ephios_vehicles")


def is_deviations_enabled():
    return apps.is_installed("ephios_deviations") and is_receiver_path_enabled("ephios_deviations")


def get_vehicles_models():
    """Lazily load Vehicle and VehicleTracker when ephios-vehicles is installed and enabled."""
    if not is_vehicles_enabled():
        return None
    try:
        from ephios_vehicles.models import Vehicle, VehicleTracker
    except ImportError:
        return None
    return Vehicle, VehicleTracker


def get_deviation_models():
    """Lazily load Deviation and DeviationType when ephios-deviations is installed and enabled."""
    if not is_deviations_enabled():
        return None
    try:
        from ephios_deviations.models import Deviation, DeviationType
    except ImportError:
        return None
    return Deviation, DeviationType


def map_tile_url():
    return global_preferences_registry.manager()["map__tile_url"]


def map_tile_attribution():
    return global_preferences_registry.manager()["map__tile_attribution"]


def map_sea_tile_url():
    return global_preferences_registry.manager().get("map__sea_tile_url", no_cache=True) or DEFAULT_SEA_TILE_URL


def map_default_center():
    preferences = global_preferences_registry.manager()
    return float(preferences["map__default_latitude"]), float(preferences["map__default_longitude"])


def map_default_zoom():
    return int(global_preferences_registry.manager()["map__default_zoom"])


def map_tile_origin(url=None):
    tile_url = map_tile_url() if url is None else url
    parsed = urlsplit(tile_url)
    if not (parsed.scheme and parsed.netloc):
        return ""
    netloc = parsed.netloc.replace("{s}", "*")
    return f"{parsed.scheme}://{netloc}"


def geozone():
    """The configured home base geozone Q filter, or None when unconfigured."""
    preferences = global_preferences_registry.manager()
    raw_lat = (preferences.get("map__geozone_latitude", no_cache=True) or "").strip()
    raw_lon = (preferences.get("map__geozone_longitude", no_cache=True) or "").strip()
    if not raw_lat or not raw_lon:
        return None
    try:
        latitude, longitude = float(raw_lat), float(raw_lon)
    except ValueError:
        return None
    if not (isfinite(latitude) and isfinite(longitude)):
        return None
    radius_meters = (
        preferences.get("map__geozone_radius_meters", no_cache=True)
        or DEFAULT_GEOZONE_RADIUS_METERS
    )
    north = radius_meters / 111_111.0
    east = north / max(cos(radians(latitude)), 1e-6)
    return Q(
        latitude__range=(latitude - north, latitude + north),
        longitude__range=(longitude - east, longitude + east),
    )


def get_vehicle_deviation_type():
    """Return the configured vehicle deviation type if available, else None."""
    models = get_deviation_models()
    if models is None:
        return None
    _, DeviationType = models
    preferences = global_preferences_registry.manager()
    try:
        pk = preferences.get("internal__depo_vehicle_deviation_type", no_cache=True)
    except (KeyError, NotFoundInRegistry):
        return None
    return DeviationType.objects.filter(pk=pk).first() if pk and str(pk).isdigit() else None
