from datetime import UTC, datetime, timedelta

from django.db.models import Max, Q
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _

from ephios.core.signals import (
    nav_link,
    periodic_signal,
    register_group_permission_fields,
    settings_sections,
)
from ephios.core.views.settings import SETTINGS_MANAGEMENT_SECTION_KEY
from ephios.extra.permissions import PermissionField

from ephios_map.config import (
    geozone,
    get_deviation_models,
    get_vehicle_deviation_type,
    get_vehicles_models,
    is_vehicles_enabled,
)


@receiver(nav_link, dispatch_uid="ephios_map.signals.nav_link")
def add_nav_link(sender, request, **kwargs):
    if not is_vehicles_enabled() or not request.user.has_perm("vehicles.view_position_vehicle"):
        return []
    match = request.resolver_match
    active = bool(match and match.app_name == "map" and match.url_name != "settings")
    return [{"label": _("Map"), "url": reverse("map:map"), "active": active}]


@receiver(settings_sections, dispatch_uid="ephios_map.signals.settings_sections")
def add_settings_section(sender, request, **kwargs):
    if not request.user.is_staff:
        return []
    match = request.resolver_match
    return [
        {
            "label": _("Map"),
            "url": reverse("map:settings"),
            "active": bool(match and match.app_name == "map" and match.url_name == "settings"),
            "group": SETTINGS_MANAGEMENT_SECTION_KEY,
        }
    ]


@receiver(
    register_group_permission_fields,
    dispatch_uid="ephios_map.signals.group_permission_fields",
)
def group_permission_fields(sender, **kwargs):
    if not is_vehicles_enabled():
        return []
    return [
        (
            "vehicle_position_view",
            PermissionField(
                label=_("Can view vehicle locations"),
                help_text=_("If checked, users in this group can view vehicle locations."),
                permissions=["vehicles.view_position_vehicle"],
            ),
        ),
    ]


def report_vehicle(vehicle, since, title, text, **values):
    deviation_models = get_deviation_models()
    if deviation_models is None:
        return
    Deviation, _ = deviation_models
    from ephios_deviations.notifications import NewDeviationNotification

    title = title.format(vehicle=vehicle.name)
    if Deviation.objects.for_subject(vehicle).filter(title=title, created__gt=since).exists():
        return
    note = _("This deviation was created automatically.")
    text = f"{text.format(vehicle=vehicle.name, **values)}\n\n{note}"
    kind = get_vehicle_deviation_type()
    deviation = Deviation.report(None, title, text, subject=vehicle, type=kind)
    NewDeviationNotification.send(deviation)


@receiver(periodic_signal, dispatch_uid="ephios_map.signals.report_vehicles")
def report_vehicles(sender, **kwargs):
    zone = geozone()
    if zone is None:
        return
    vehicle_models = get_vehicles_models()
    if vehicle_models is None or get_deviation_models() is None:
        return
    Vehicle, VehicleTracker = vehicle_models
    for vehicle in Vehicle.objects.exclude(sender=""):
        limit = vehicle.fuel_limit
        last = VehicleTracker.objects.filter(imei=vehicle.sender).aggregate(
            home=Max("recorded_at", filter=zone),
            out=Max("recorded_at", filter=Q(latitude__isnull=False) & ~zone),
            full=Max("recorded_at", filter=Q(fuel__gte=limit or 0)),
        )
        home, out = last["home"], last["out"]
        full = last["full"] or datetime.min.replace(tzinfo=UTC)
        if home and out and out > home and not vehicle.bookings.unfinished().exists():
            text = _("{vehicle} has left the geozone without a registered driver, {time}.")
            when = date_format(timezone.localtime(home), "SHORT_DATETIME_FORMAT")
            report_vehicle(vehicle, home, _("Unregistered driving in {vehicle}"), text, time=when)
        wait = max(full, out or full)
        low = None not in (vehicle.fuel, limit) and vehicle.fuel < limit
        if low and home and home > wait and wait < timezone.now() - timedelta(hours=2):
            # xgettext:no-python-format
            text = _("The fuel level on {vehicle} is {fuel} %, the minimum level is {minimum} %.")
            title = _("Low fuel on {vehicle}")
            report_vehicle(vehicle, full, title, text, fuel=vehicle.fuel, minimum=limit)
