# ephios-map

Live **Vehicle Positions & Route Tracks Map** plugin for stock [ephios](https://ephios.de/) (`>= 0.27`).

`ephios-map` is a companion plugin for [`ephios-vehicles`](https://github.com/) that displays real-time vehicle GPS/AIS positions and historical route tracks (up to 8 days) on an interactive Leaflet map.

## Features

- **Live vehicle map (`/map/`)**: Interactive Leaflet map (with Leaflet assets bundled locally—no external CDN required) polling vehicle positions and route tracks every 30 seconds.
- **Time range & vehicle filtering**: Filter displayed tracks by time window (last hour, 6 hours, 24 hours, or 7 days; clamped server-side to 8 days) and toggle individual vehicle tracks on/off.
- **JSON telemetry feed (`/map/positions/`)**: Authenticated, permission-checked endpoint returning latest coordinates and track points for all vehicles visible to the user.
- **Dedicated position permission**: Exposes a **Can view vehicle locations** (`vehicles.view_position_vehicle`) permission field on ephios groups, separate from general vehicle visibility (`vehicles.view_vehicle`).
- **CSP-compliant configurable tiles**: Map tile server URL, attribution, default center, and zoom level are configurable via Django settings; the view's `Content-Security-Policy` `img-src` directive is automatically updated with the configured tile origin (including `{s}` subdomain wildcards).
- **Graceful standalone behavior**: Can be installed, migrated, and checked on pure stock `ephios >= 0.27` even if `ephios-vehicles` is not installed or disabled—the navigation link and group permission field stay hidden, and map views return HTTP 404 until `ephios-vehicles` is installed and enabled.

## Installation

Install `ephios-map` alongside `ephios-vehicles` in your ephios Python environment:

```bash
pip install ephios-vehicles ephios-map
```

Ephios discovers the plugin automatically via the `ephios.plugins` entry point (`ephios_map = "ephios_map.apps.PluginApp"`). No edits to `ephios.settings`, `INSTALLED_APPS`, `MIDDLEWARE`, or `urls.py` are required.

Enable both **Vehicle Management** (`ephios_vehicles`) and **Map** (`ephios_map`) under **Settings -> Instance -> Enabled plugins**.

Then grant groups the **Can view vehicle locations** permission (in addition to **Can view vehicles and bookings**) under **Groups**.

## Configuration

All map display settings are optional Django settings (for example in your local settings module or environment wrapper):

| Setting | Default | Description |
| --- | --- | --- |
| `EPHIOS_MAP_TILE_URL` | `"https://tile.openstreetmap.org/{z}/{x}/{y}.png"` | Slippy-map XYZ/WMTS tile template URL passed to Leaflet's `L.tileLayer()`. Its origin is automatically added to the view's CSP `img-src` header (with `{s}` translated to `*`). |
| `EPHIOS_MAP_TILE_ATTRIBUTION` | `"© OpenStreetMap contributors"` | Map attribution text shown in the Leaflet attribution control. |
| `EPHIOS_MAP_DEFAULT_CENTER` | `(51.1657, 10.4515)` | Initial `(latitude, longitude)` center of the map. |
| `EPHIOS_MAP_DEFAULT_ZOOM` | `12` | Initial Leaflet zoom level. |

### Example: Norwegian topographic tiles (Kartverket)

```python
EPHIOS_MAP_TILE_URL = (
    "https://cache.kartverket.no/v1/wmts/1.0.0/topo/default/webmercator/{z}/{y}/{x}.png"
)
EPHIOS_MAP_TILE_ATTRIBUTION = "© Kartverket"
EPHIOS_MAP_DEFAULT_CENTER = (59.9139, 10.7522)
EPHIOS_MAP_DEFAULT_ZOOM = 12
```

## Compatibility

- Tested against pure stock `ephios==0.27.1` both standalone (without `ephios-vehicles`) and together with `ephios-vehicles`.
- Python `>= 3.11`

## License

MIT License. See [LICENSE](LICENSE).
