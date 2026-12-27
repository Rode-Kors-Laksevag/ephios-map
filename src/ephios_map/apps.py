from django.utils.translation import gettext_lazy as _

from ephios.core.plugins import PluginConfig


class PluginApp(PluginConfig):
    name = "ephios_map"
    label = "map"

    class EphiosPluginMeta:
        name = _("Map")
        author = "Laksevåg Røde Kors"
        description = _("This plugin shows where the vehicles are and the tracks they drove.")

    def ready(self):
        from . import signals  # noqa: F401
