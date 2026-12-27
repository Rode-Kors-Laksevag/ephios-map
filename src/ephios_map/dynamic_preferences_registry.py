from django.utils.translation import gettext_lazy as _
from dynamic_preferences.preferences import Section
from dynamic_preferences.registries import global_preferences_registry
from dynamic_preferences.types import FloatPreference, IntegerPreference, StringPreference

DEFAULT_MAP_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_MAP_TILE_ATTRIBUTION = "© OpenStreetMap contributors"
DEFAULT_MAP_LATITUDE = 51.1657
DEFAULT_MAP_LONGITUDE = 10.4515
DEFAULT_MAP_ZOOM = 12

map_global_section = Section("map", verbose_name=_("Map"))


@global_preferences_registry.register
class MapTileUrl(StringPreference):
    name = "tile_url"
    verbose_name = _("Tile URL")
    help_text = _(
        "Slippy-map tile URL template passed to Leaflet (e.g. "
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png). Its origin is automatically added "
        "to the map view's Content-Security-Policy img-src header."
    )
    section = map_global_section
    default = DEFAULT_MAP_TILE_URL
    required = True


@global_preferences_registry.register
class MapTileAttribution(StringPreference):
    name = "tile_attribution"
    verbose_name = _("Tile attribution")
    help_text = _("Attribution text shown in the Leaflet attribution control.")
    section = map_global_section
    default = DEFAULT_MAP_TILE_ATTRIBUTION
    required = False


@global_preferences_registry.register
class MapDefaultLatitude(FloatPreference):
    name = "default_latitude"
    verbose_name = _("Default latitude")
    help_text = _("Initial map center latitude.")
    section = map_global_section
    default = DEFAULT_MAP_LATITUDE
    required = True
    field_kwargs = {"min_value": -90.0, "max_value": 90.0}


@global_preferences_registry.register
class MapDefaultLongitude(FloatPreference):
    name = "default_longitude"
    verbose_name = _("Default longitude")
    help_text = _("Initial map center longitude.")
    section = map_global_section
    default = DEFAULT_MAP_LONGITUDE
    required = True
    field_kwargs = {"min_value": -180.0, "max_value": 180.0}


@global_preferences_registry.register
class MapDefaultZoom(IntegerPreference):
    name = "default_zoom"
    verbose_name = _("Default zoom")
    help_text = _("Initial Leaflet zoom level (0 to 18).")
    section = map_global_section
    default = DEFAULT_MAP_ZOOM
    required = True
    field_kwargs = {"min_value": 0, "max_value": 18}
