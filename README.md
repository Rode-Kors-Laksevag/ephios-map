# ephios-map

Live **Vehicle Positions & Route Tracks Map** plugin for stock [ephios](https://ephios.de/) (`>= 0.27`).

`ephios-map` is a companion plugin for [`ephios-vehicles`](https://github.com/) that displays real-time vehicle GPS/AIS positions and historical route tracks (up to 8 days) on an interactive Leaflet map.

## Features

- **Live vehicle map (`/map/`)**: Interactive Leaflet map (with Leaflet assets bundled locally—no external CDN required) polling vehicle positions and route tracks every 30 seconds.
- **Time range & vehicle filtering**: Filter displayed tracks by time window (last hour, 6 hours, 24 hours, or 7 days; clamped server-side to 8 days) and toggle individual vehicle tracks on/off.
- **JSON telemetry feed (`/map/positions/`)**: Authenticated, permission-checked endpoint returning latest coordinates and track points for all vehicles visible to the user.
- **Dedicated position permission**: Exposes a **Can view vehicle locations** (`vehicles.view_position_vehicle`) permission field on ephios groups, separate from general vehicle visibility (`vehicles.view_vehicle`).
- **Centralized Map & Geozone Settings UI**: Map tile URL, attribution, nautical chart tile URL (shared with `ephios-vehicles` boat planner & OpenDrift maps), default latitude/longitude/zoom, and home-base geozone coordinates/radius are all configured in **Settings -> Management -> Map** (`/map/settings/`) via `django-dynamic-preferences`, with dynamic CSP `img-src` updates for configured tile origins.
- **Automatic Geozone & Low-Fuel Monitoring**: When home-base geozone coordinates are configured and `ephios-vehicles` + `ephios-deviations` are enabled, automatically reports deviations for vehicles leaving the geozone without an active driver or returning with low fuel.
- **Graceful standalone behavior**: Can be installed, migrated, and checked on pure stock `ephios >= 0.27` even if `ephios-vehicles` is not installed or disabled—map preferences remain configurable by staff under **Settings -> Management -> Map**, while the navigation link and group permission field stay hidden and `/map/` views return HTTP 404 until `ephios-vehicles` is installed and enabled.

## Installation

Install `ephios-map` alongside `ephios-vehicles` in your ephios Python environment:

```bash
pip install ephios-vehicles ephios-map
```

Ephios discovers the plugin automatically via the `ephios.plugins` entry point (`ephios_map = "ephios_map.apps.PluginApp"`). No edits to `ephios.settings`, `INSTALLED_APPS`, `MIDDLEWARE`, or `urls.py` are required.

Enable both **Vehicle Management** (`ephios_vehicles`) and **Map** (`ephios_map`) under **Settings -> Management -> General -> Enabled plugins**.

Then grant groups the **Can view vehicle locations** permission (in addition to **Can view vehicles and bookings**) under **Groups**.

## Configuration

Staff users can configure all map and geozone preferences in the ephios web interface under **Settings -> Management -> Map** (`/map/settings/`). No `settings.py` edits or environment variables are needed.

All settings are registered as global `django-dynamic-preferences` under section `map`:

| Preference | Default | Description |
| --- | --- | --- |
| `map__tile_url` | `"https://tile.openstreetmap.org/{z}/{x}/{y}.png"` | Slippy-map XYZ/WMTS tile template URL passed to Leaflet's `L.tileLayer()`. Its origin is automatically added to the view's CSP `img-src` header (with `{s}` translated to `*`). |
| `map__tile_attribution` | `"© OpenStreetMap contributors"` | Map attribution text shown in the Leaflet attribution control. |
| `map__sea_tile_url` | Kartverket sea chart WMTS | Slippy-map tile template URL for nautical charts used by boat mission planner & OpenDrift maps in `ephios-vehicles`. |
| `map__default_latitude` | `51.1657` | Initial center latitude of the map (`-90` to `90`); also used as fallback center for boat maps. |
| `map__default_longitude` | `10.4515` | Initial center longitude of the map (`-180` to `180`); also used as fallback center for boat maps. |
| `map__default_zoom` | `12` | Initial Leaflet zoom level (`0` to `18`). |
| `map__geozone_latitude` | `""` (disabled) | Home base latitude in decimal degrees for automatic vehicle geozone & low-fuel deviation reporting. |
| `map__geozone_longitude` | `""` (disabled) | Home base longitude in decimal degrees for automatic vehicle geozone & low-fuel deviation reporting. |
| `map__geozone_radius_meters` | `300` | Half-width in meters of the home base geozone box around the configured coordinates. |

### Example: Norwegian topographic tiles (Kartverket)

Under **Settings -> Management -> Map**, set:

- **Tile URL**: `https://cache.kartverket.no/v1/wmts/1.0.0/topo/default/webmercator/{z}/{y}/{x}.png`
- **Tile attribution**: `© Kartverket`
- **Default latitude**: `59.9139`
- **Default longitude**: `10.7522`
- **Default zoom**: `12`

## Compatibility

- Tested against pure stock `ephios==0.27.1` both standalone (without `ephios-vehicles`) and together with `ephios-vehicles`.
- Python `>= 3.11`

## License

MIT License. See [LICENSE](LICENSE).
