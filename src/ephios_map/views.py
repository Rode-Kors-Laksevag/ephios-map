from datetime import UTC, datetime, timedelta

from csp.decorators import csp_update
from django.contrib.messages.views import SuccessMessageMixin
from django.http import Http404, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, TemplateView
from dynamic_preferences.forms import global_preference_form_builder

from ephios.extra.mixins import CustomPermissionRequiredMixin, StaffRequiredMixin

from ephios_map.config import (
    get_vehicles_models,
    is_map_enabled,
    map_default_center,
    map_default_zoom,
    map_tile_attribution,
    map_tile_origin,
    map_tile_url,
)


EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def moment(value, default):
    try:
        return EPOCH + timedelta(milliseconds=int(value))
    except (TypeError, ValueError, OverflowError):
        return default


def point(reading):
    if reading is None:
        return None
    return [reading.latitude, reading.longitude, round(reading.recorded_at.timestamp() * 1000)]


class MapSettingsView(StaffRequiredMixin, SuccessMessageMixin, FormView):
    template_name = "map/settings.html"
    success_message = _("Settings saved successfully.")

    def get_form_class(self):
        return global_preference_form_builder(section="map")

    def form_valid(self, form):
        form.update_preferences()
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("map:settings")


class MapView(CustomPermissionRequiredMixin, TemplateView):
    permission_required = "vehicles.view_position_vehicle"
    template_name = "map/map.html"

    def dispatch(self, request, *args, **kwargs):
        if not is_map_enabled() or get_vehicles_models() is None:
            raise Http404("Vehicle map requires both ephios-map and ephios-vehicles to be enabled.")
        origin = map_tile_origin()
        handler = super().dispatch
        if origin:
            handler = csp_update({"img-src": [origin]})(handler)
        return handler(request, *args, **kwargs)

    @cached_property
    def located(self):
        models = get_vehicles_models()
        if models is None:
            return []
        Vehicle, _ = models
        return Vehicle.objects.permitted(self.request.user, "vehicles.view_vehicle")

    def get_context_data(self, **kwargs):
        lat, lng = map_default_center()
        return super().get_context_data(
            tiles_url=map_tile_url(),
            tiles_attribution=map_tile_attribution(),
            default_lat=str(lat),
            default_lng=str(lng),
            default_zoom=str(map_default_zoom()),
            **kwargs,
        )


class MapPositionsView(MapView):
    def get(self, request, *args, **kwargs):
        models = get_vehicles_models()
        if models is None:
            raise Http404("Vehicle map requires the ephios-vehicles plugin.")
        _, VehicleTracker = models
        now = timezone.now()
        start = max(moment(request.GET.get("from"), now), now - timedelta(days=8))
        tracks = {vehicle.sender: [] for vehicle in self.located if vehicle.sender}
        if tracks:
            readings = VehicleTracker.objects.filter(
                imei__in=tracks, recorded_at__gte=start, latitude__isnull=False
            )
            for reading in readings.order_by("recorded_at"):
                tracks[reading.imei].append(point(reading))
        return JsonResponse({
            "positions": {vehicle.pk: point(vehicle.position) for vehicle in self.located},
            "tracks": {vehicle.pk: tracks.get(vehicle.sender, []) for vehicle in self.located},
        })
