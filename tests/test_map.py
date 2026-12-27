from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from dynamic_preferences.registries import global_preferences_registry
from guardian.shortcuts import assign_perm

from ephios.core.forms.users import GroupForm
from ephios.core.models import UserProfile
from ephios.core.signals import register_group_permission_fields
from tests.conftest import enable_map_plugins, enabled_plugins

ephios_vehicles_models = pytest.importorskip("ephios_vehicles.models")
Vehicle = ephios_vehicles_models.Vehicle
VehicleTracker = ephios_vehicles_models.VehicleTracker


def fix(imei, recorded, latitude, longitude=10.75):
    return VehicleTracker.objects.create(
        imei=imei, recorded_at=recorded, latitude=latitude, longitude=longitude
    )


def milliseconds(moment):
    return round(moment.timestamp() * 1000)


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=["testserver"])
class MapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        enable_map_plugins()
        cls.booker = UserProfile.objects.create(email="booker@example.test", display_name="Booker")
        group = Group.objects.create(name="Bookers")
        assign_perm("vehicles.view_vehicle", group)
        assign_perm("vehicles.view_position_vehicle", group)
        cls.booker.groups.add(group)

        cls.viewer = UserProfile.objects.create(email="viewer@example.test", display_name="Viewer")
        cls.staff = UserProfile.objects.create(
            email="staff@example.test", display_name="Staff", is_staff=True
        )
        cls.car = Vehicle.objects.create(
            name="Vehicle 51",
            type=Vehicle.CAR,
            model="Station Wagon",
            sender="000000000000000",
        )
        cls.car2 = Vehicle.objects.create(
            name="Vehicle 52",
            type=Vehicle.CAR,
            model="Transport Van",
        )
        cls.boat = Vehicle.objects.create(
            name="Boat 66",
            type=Vehicle.BOAT,
            sender="257790190",
        )

    def feed(self, start=None, **query):
        if start is not None:
            query["from"] = milliseconds(start)
        response = self.client.get(reverse("map:positions"), query)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def track(self, start=None, **query):
        points = self.feed(start, **query)["tracks"][str(self.car.pk)]
        return [latitude for latitude, longitude, recorded in points]

    def every_vehicle(self):
        return {str(pk) for pk in Vehicle.objects.values_list("pk", flat=True)}

    def test_the_page_carries_the_controls_the_script_reads(self):
        self.client.force_login(self.booker)
        page = self.client.get(reverse("map:map"))
        hooks = [
            'id="vehicle-map"',
            f'data-positions-url="{reverse("map:positions")}"',
            'data-tiles-url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"',
            'data-tiles-attribution="© OpenStreetMap contributors"',
            'data-default-lat="51.1657"',
            'data-default-lng="10.4515"',
            'data-default-zoom="12"',
            "map/leaflet/leaflet.css",
            "map/leaflet/leaflet.js",
            'id="vehicle-map-filter"',
            'name="period"',
            f'name="track" value="{self.car.pk}"',
        ]
        hooks += [f'<option value="{value}">' for value in ("1", "6", "24", "168")]
        for hook in hooks:
            self.assertContains(page, hook)
        self.assertNotContains(page, "vehicles/leaflet/")
        self.assertIn("https://tile.openstreetmap.org", page["Content-Security-Policy"])
        self.assertNotIn("tile.openstreetmap.org", self.client.get("/")["Content-Security-Policy"])

    def test_custom_map_preferences_via_settings_view_and_dynamic_csp(self):
        settings_url = reverse("map:settings")
        self.client.force_login(self.staff)
        instance_settings = self.client.get(reverse("core:settings_instance"))
        self.assertContains(instance_settings, settings_url)

        post_response = self.client.post(
            settings_url,
            {
                "map__tile_url": (
                    "https://cache.kartverket.no/v1/wmts/1.0.0/topo/default/webmercator/{z}/{y}/{x}.png"
                ),
                "map__tile_attribution": "© Kartverket",
                "map__sea_tile_url": "",
                "map__default_latitude": "59.9139",
                "map__default_longitude": "10.7522",
                "map__default_zoom": "10",
                "map__geozone_latitude": "",
                "map__geozone_longitude": "",
                "map__geozone_radius_meters": "300",
            },
        )
        self.assertRedirects(post_response, settings_url)

        self.client.force_login(self.booker)
        with translation.override("de"):
            page = self.client.get(reverse("map:map"))
            self.assertContains(page, 'data-tiles-url="https://cache.kartverket.no/')
            self.assertContains(page, 'data-tiles-attribution="© Kartverket"')
            self.assertContains(page, 'data-default-lat="59.9139"')
            self.assertContains(page, 'data-default-lng="10.7522"')
            self.assertContains(page, 'data-default-zoom="10"')
            self.assertIn("https://cache.kartverket.no", page["Content-Security-Policy"])
            self.assertNotIn("tile.openstreetmap.org", page["Content-Security-Policy"])
            self.assertNotIn("cache.kartverket.no", self.client.get("/")["Content-Security-Policy"])

        preferences = global_preferences_registry.manager()
        preferences["map__tile_url"] = "https://{s}.tiles.example.test/{z}/{x}/{y}.png"
        page = self.client.get(reverse("map:map"))
        self.assertIn("https://*.tiles.example.test", page["Content-Security-Policy"])

    def test_the_feed_has_each_visible_vehicles_position_and_track(self):
        now = timezone.now()
        fix(self.car.sender, now - timedelta(minutes=30), 60.2)
        fix(self.car.sender, now, 60.3)
        VehicleTracker.objects.create(imei=self.car.sender, recorded_at=now - timedelta(minutes=1))
        self.client.force_login(self.booker)
        data = self.feed(now - timedelta(hours=1))
        car, boat = str(self.car.pk), str(self.boat.pk)
        self.assertEqual(data["positions"][car], [60.3, 10.75, milliseconds(now)])
        self.assertEqual(
            data["tracks"][car],
            [
                [60.2, 10.75, milliseconds(now - timedelta(minutes=30))],
                [60.3, 10.75, milliseconds(now)],
            ],
        )
        self.assertIsNone(data["positions"][boat])
        self.assertEqual(data["tracks"][boat], [])
        # Without a start the feed only says where the vehicles are.
        self.assertEqual(self.feed()["tracks"][car], [])

        self.client.force_login(self.viewer)
        assign_perm("vehicles.view_position_vehicle", self.viewer)
        self.assertEqual(self.feed()["positions"], {})
        assign_perm("vehicles.view_vehicle", self.viewer)
        self.assertEqual(set(self.feed()["positions"]), self.every_vehicle())

    def test_tracks_run_from_the_start_until_now_and_reach_back_at_most_eight_days(self):
        now = timezone.now()
        fix(self.car.sender, now - timedelta(days=9), 59.9)
        fix(self.car.sender, now - timedelta(days=1), 60.1)
        fix(self.car.sender, now - timedelta(hours=2), 60.2)
        fix(self.car.sender, now, 60.3)
        self.client.force_login(self.booker)
        self.assertEqual(self.track(now - timedelta(hours=3)), [60.2, 60.3])
        self.assertEqual(self.track(now - timedelta(days=2)), [60.1, 60.2, 60.3])
        self.assertEqual(self.track(now - timedelta(days=30)), [60.1, 60.2, 60.3])
        self.assertEqual(self.track(now + timedelta(hours=1)), [])

    def test_bad_input_is_ignored_rather_than_an_error(self):
        fix(self.car.sender, timezone.now(), 60.3)
        self.client.force_login(self.booker)
        for value in ("abc", "", "1e3", "99999999999999999999", "-99999999999999999", "2026-10-01"):
            self.assertEqual(self.track(**{"from": value}), [])
        # The last millisecond before year 1 is no date at all; the first one is clamped like any other.
        self.assertEqual(self.track(**{"from": "-62135596800001"}), [])
        for value in ("0", "-62135596800000"):
            self.assertEqual(self.track(**{"from": value}), [60.3])

    def test_where_a_vehicle_is_asks_its_own_permission(self):
        # Anonymous users are redirected to login when plugins are enabled.
        anon_response = self.client.get(reverse("map:map"))
        self.assertEqual(anon_response.status_code, 302)

        self.client.force_login(self.viewer)
        assign_perm("vehicles.view_vehicle", self.viewer)
        self.assertNotContains(self.client.get("/"), reverse("map:map"))
        self.assertNotContains(
            self.client.get(reverse("vehicles:vehicle_list")), reverse("map:map")
        )
        self.assertEqual(self.client.get(reverse("map:map")).status_code, 403)
        self.assertEqual(self.client.get(reverse("map:positions")).status_code, 403)
        assign_perm("vehicles.view_position_vehicle", self.viewer)
        page = self.client.get(reverse("map:map"))
        self.assertContains(page, f'name="track" value="{self.car.pk}"')
        self.assertContains(self.client.get("/"), reverse("map:map"))
        self.assertEqual(set(self.feed()["positions"]), self.every_vehicle())

    def test_a_vehicle_name_is_text_on_the_page(self):
        self.car.name = "<b>Unit 51</b>"
        self.car.save(update_fields=["name"])
        self.client.force_login(self.booker)
        page = self.client.get(reverse("map:map"))
        self.assertContains(page, "&lt;b&gt;Unit 51&lt;/b&gt;")
        self.assertNotContains(page, "<b>Unit 51</b>")

    def test_a_boat_is_placed_by_its_ais_fix_and_never_geocoded(self):
        self.boat.sender = "257790190"
        self.boat.save(update_fields=["sender"])
        fix(self.boat.sender, timezone.now(), 59.9139, 10.7522)
        self.client.force_login(self.booker)
        with mock.patch("ephios_vehicles.models.requests.get") as untouched:
            position = self.feed()["positions"][str(self.boat.pk)]
            untouched.assert_not_called()
        self.assertEqual(position[:2], [59.9139, 10.7522])

    def test_group_permission_field_assigns_and_removes_view_position_vehicle(self):
        group = Group.objects.create(name="Dispatchers")
        form = GroupForm(instance=group)
        self.assertIn("vehicle_position_view", form.fields)
        self.assertFalse(form.fields["vehicle_position_view"].initial)

        save_form = GroupForm(
            data={"name": "Dispatchers", "vehicle_position_view": True},
            instance=group,
        )
        self.assertTrue(save_form.is_valid(), save_form.errors)
        save_form.save()
        self.assertTrue(
            group.permissions.filter(
                content_type__app_label="vehicles", codename="view_position_vehicle"
            ).exists()
        )

        refreshed = GroupForm(instance=group)
        self.assertTrue(refreshed.fields["vehicle_position_view"].initial)

        revoke_form = GroupForm(
            data={"name": "Dispatchers", "vehicle_position_view": False},
            instance=group,
        )
        self.assertTrue(revoke_form.is_valid(), revoke_form.errors)
        revoke_form.save()
        self.assertFalse(
            group.permissions.filter(
                content_type__app_label="vehicles", codename="view_position_vehicle"
            ).exists()
        )

    def test_disabling_vehicles_or_map_plugin_hides_map_and_returns_404(self):
        admin = UserProfile.objects.create(
            email="admin@example.test", display_name="Admin", is_staff=True, is_superuser=True
        )
        self.client.force_login(admin)
        for plugins in (("ephios_map",), ("ephios_vehicles",)):
            with enabled_plugins(*plugins):
                self.assertEqual(self.client.get(reverse("map:map")).status_code, 404)
                self.assertEqual(self.client.get(reverse("map:positions")).status_code, 404)
                self.assertNotContains(self.client.get("/"), reverse("map:map"))
                fields = [
                    key
                    for _, entries in register_group_permission_fields.send(sender=None)
                    for key, _ in entries
                ]
                self.assertNotIn("vehicle_position_view", fields)
                self.assertNotContains(
                    self.client.get(reverse("core:group_add")),
                    'name="vehicle_position_view"',
                )
                instance_settings = self.client.get(reverse("core:settings_instance"))
                if "ephios_map" in plugins:
                    self.assertContains(instance_settings, reverse("map:settings"))
                else:
                    self.assertNotContains(instance_settings, reverse("map:settings"))

    def test_geozone_monitoring_noop_when_unconfigured_and_reports_when_configured(self):
        from ephios_map.signals import report_vehicles

        now = timezone.now()
        self.car.fuel = 10
        self.car.fuel_limit = 25
        self.car.save(update_fields=["fuel", "fuel_limit"])
        fix(self.car.sender, now, 60.5, 5.5)

        # Unconfigured geozone is always a no-op (even without ephios-deviations).
        report_vehicles(None)

        try:
            from ephios_deviations.models import Deviation
        except ImportError:
            return

        preferences = global_preferences_registry.manager()
        self.addCleanup(preferences.__setitem__, "map__geozone_latitude", "")
        self.addCleanup(preferences.__setitem__, "map__geozone_longitude", "")
        self.addCleanup(preferences.__setitem__, "map__geozone_radius_meters", 300)
        preferences["map__geozone_latitude"] = "60.387"
        preferences["map__geozone_longitude"] = "5.298"
        preferences["map__geozone_radius_meters"] = 300

        with enabled_plugins("ephios_map", "ephios_vehicles", "ephios_deviations"):
            VehicleTracker.objects.filter(imei=self.car.sender).delete()
            for hours_ago, lat, lon in ((4, 60.387, 5.298), (3, 60.5, 5.5), (0, 60.387, 5.298)):
                fix(self.car.sender, now - timedelta(hours=hours_ago), lat, lon)
            report_vehicles(None)
            self.assertEqual(Deviation.objects.for_subject(self.car).count(), 1)
            self.assertIn("Low fuel", Deviation.objects.for_subject(self.car).get().title)

            fix(self.car.sender, now + timedelta(minutes=1), 60.5, 5.5)
            report_vehicles(None)
            titles = list(Deviation.objects.for_subject(self.car).values_list("title", flat=True))
            self.assertTrue(any("Unregistered driving" in title for title in titles))
