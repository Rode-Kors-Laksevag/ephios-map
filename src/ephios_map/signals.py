from django.dispatch import receiver
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from ephios.core.signals import nav_link, register_group_permission_fields
from ephios.extra.permissions import PermissionField

from ephios_map.config import is_vehicles_enabled


@receiver(nav_link, dispatch_uid="ephios_map.signals.nav_link")
def add_nav_link(sender, request, **kwargs):
    if not is_vehicles_enabled() or not request.user.has_perm("vehicles.view_position_vehicle"):
        return []
    active = bool(request.resolver_match and request.resolver_match.app_name == "map")
    return [{"label": _("Map"), "url": reverse("map:map"), "active": active}]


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
