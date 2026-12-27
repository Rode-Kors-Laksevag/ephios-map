from urllib.parse import urlsplit

from django.apps import apps
from django.conf import settings

from ephios.core.plugins import is_receiver_path_enabled

DEFAULT_MAP_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_MAP_TILE_ATTRIBUTION = "© OpenStreetMap contributors"
DEFAULT_MAP_CENTER = (51.1657, 10.4515)
DEFAULT_MAP_ZOOM = 12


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
    return getattr(settings, "EPHIOS_MAP_TILE_URL", DEFAULT_MAP_TILE_URL)


def map_tile_attribution():
    return getattr(settings, "EPHIOS_MAP_TILE_ATTRIBUTION", DEFAULT_MAP_TILE_ATTRIBUTION)


def map_default_center():
    center = getattr(settings, "EPHIOS_MAP_DEFAULT_CENTER", DEFAULT_MAP_CENTER)
    return float(center[0]), float(center[1])


def map_default_zoom():
    return int(getattr(settings, "EPHIOS_MAP_DEFAULT_ZOOM", DEFAULT_MAP_ZOOM))


def map_tile_origin(url=None):
    tile_url = map_tile_url() if url is None else url
    parsed = urlsplit(tile_url)
    if not (parsed.scheme and parsed.netloc):
        return ""
    netloc = parsed.netloc.replace("{s}", "*")
    return f"{parsed.scheme}://{netloc}"
