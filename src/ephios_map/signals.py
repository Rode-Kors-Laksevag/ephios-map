from django.dispatch import receiver
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from ephios.core.signals import nav_link, register_group_permission_fields, settings_sections
from ephios.core.views.settings import SETTINGS_MANAGEMENT_SECTION_KEY
from ephios.extra.permissions import PermissionField

from ephios_map.config import is_vehicles_enabled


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
