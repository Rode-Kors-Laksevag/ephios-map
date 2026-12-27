from urllib.parse import urlsplit

from django.apps import apps
from dynamic_preferences.registries import global_preferences_registry

from ephios.core.plugins import is_receiver_path_enabled


def is_map_enabled():
    return is_receiver_path_enabled("ephios_map")


def is_vehicles_enabled():
    return apps.is_installed("ephios_vehicles") and is_receiver_path_enabled("ephios_vehicles")


def get_vehicles_models():
    """Lazily load Vehicle and VehicleTracker when ephios-vehicles is installed and enabled."""
    if not is_vehicles_enabled():
        return None
    try:
        from ephios_vehicles.models import Vehicle, VehicleTracker
    except ImportError:
        return None
    return Vehicle, VehicleTracker


def map_tile_url():
    return global_preferences_registry.manager()["map__tile_url"]


def map_tile_attribution():
    return global_preferences_registry.manager()["map__tile_attribution"]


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
