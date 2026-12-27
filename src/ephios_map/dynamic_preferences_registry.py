from django import forms
from django.utils.translation import gettext_lazy as _
from dynamic_preferences.preferences import Section
from dynamic_preferences.registries import global_preferences_registry
from dynamic_preferences.types import FloatPreference, IntegerPreference, StringPreference

DEFAULT_MAP_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_MAP_TILE_ATTRIBUTION = "© OpenStreetMap contributors"
DEFAULT_SEA_TILE_URL = (
    "https://cache.kartverket.no/v1/wmts/1.0.0/sjokartraster/default/webmercator/{z}/{y}/{x}.png"
)
DEFAULT_MAP_LATITUDE = 51.1657
DEFAULT_MAP_LONGITUDE = 10.4515
DEFAULT_MAP_ZOOM = 12
DEFAULT_GEOZONE_RADIUS_METERS = 300

map_global_section = Section("map", verbose_name=_("Map"))


def _validate_coordinate(value, minimum, maximum):
    text = (value or "").strip()
    if not text:
        return
    try:
        coord = float(text)
    except ValueError:
        raise forms.ValidationError(_("Enter a valid number.")) from None
    if not (minimum <= coord <= maximum):
        raise forms.ValidationError(
            _("Ensure this value is between %(min)s and %(max)s.")
            % {"min": minimum, "max": maximum}
        )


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
class MapSeaTileUrl(StringPreference):
    name = "sea_tile_url"
    verbose_name = _("Nautical chart tile URL")
    help_text = _(
        "Slippy-map tile URL template for nautical charts used by the boat mission planner "
        "and OpenDrift maps (leave empty for Kartverket sea chart WMTS)."
    )
    section = map_global_section
    default = DEFAULT_SEA_TILE_URL
    required = False


@global_preferences_registry.register
class MapDefaultLatitude(FloatPreference):
    name = "default_latitude"
    verbose_name = _("Default latitude")
    help_text = _("Initial map center latitude (also used as fallback for boat maps).")
    section = map_global_section
    default = DEFAULT_MAP_LATITUDE
    required = True
    field_kwargs = {"min_value": -90.0, "max_value": 90.0}


@global_preferences_registry.register
class MapDefaultLongitude(FloatPreference):
    name = "default_longitude"
    verbose_name = _("Default longitude")
    help_text = _("Initial map center longitude (also used as fallback for boat maps).")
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


@global_preferences_registry.register
class GeozoneLatitude(StringPreference):
    name = "geozone_latitude"
    verbose_name = _("Geozone latitude")
    help_text = _(
        "Home base latitude in decimal degrees (for example 60.387) used for automatic "
        "vehicle geozone and low-fuel deviation reporting. Leave empty to disable."
    )
    section = map_global_section
    default = ""
    required = False

    def validate(self, value):
        _validate_coordinate(value, -90.0, 90.0)


@global_preferences_registry.register
class GeozoneLongitude(StringPreference):
    name = "geozone_longitude"
    verbose_name = _("Geozone longitude")
    help_text = _(
        "Home base longitude in decimal degrees (for example 5.298) used for automatic "
        "vehicle geozone and low-fuel deviation reporting. Leave empty to disable."
    )
    section = map_global_section
    default = ""
    required = False

    def validate(self, value):
        _validate_coordinate(value, -180.0, 180.0)


@global_preferences_registry.register
class GeozoneRadiusMeters(IntegerPreference):
    name = "geozone_radius_meters"
    verbose_name = _("Geozone radius (meters)")
    help_text = _(
        "Half-width in meters of the home base geozone box around the configured coordinates."
    )
    section = map_global_section
    default = DEFAULT_GEOZONE_RADIUS_METERS
    field_kwargs = {"min_value": 1}
