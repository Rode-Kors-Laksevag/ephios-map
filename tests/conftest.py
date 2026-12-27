from contextlib import contextmanager

import pytest
from django.apps import apps
from django.core.cache import cache
from django.test import TestCase, TransactionTestCase
from django.utils import translation
from dynamic_preferences.registries import global_preferences_registry


@contextmanager
def enabled_plugins(*modules):
    preferences = global_preferences_registry.manager()
    before = list(preferences["general__enabled_plugins"])
    preferences["general__enabled_plugins"] = list(modules)
    cache.clear()
    try:
        yield
    finally:
        preferences["general__enabled_plugins"] = before
        cache.clear()


def enable_map_plugins():
    preferences = global_preferences_registry.manager()
    enabled = list(preferences["general__enabled_plugins"])
    changed = False
    for plugin in ("ephios_map", "ephios_vehicles"):
        if plugin == "ephios_vehicles" and not apps.is_installed("ephios_vehicles"):
            continue
        if plugin not in enabled:
            enabled.append(plugin)
            changed = True
    if changed:
        preferences["general__enabled_plugins"] = enabled
    cache.clear()


@pytest.fixture(autouse=True)
def _test_settings(settings):
    """Disable django-compressor, use fast password hashing, and force English in tests."""
    settings.COMPRESS_ENABLED = False
    settings.COMPRESS_PRECOMPILERS = ()
    settings.LANGUAGE_CODE = "en"
    settings.LANGUAGES = [("en", "English"), ("de", "German")]
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.SECURE_SSL_REDIRECT = False
    if "testserver" not in settings.ALLOWED_HOSTS:
        settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "testserver"]
    with translation.override("en"):
        yield


@pytest.fixture(autouse=True)
def _enable_plugins(request):
    """Enable ephios_map (and ephios_vehicles when installed) for database tests."""
    if "django_db_setup" in request.fixturenames or (
        getattr(request.node, "cls", None) is not None
        and issubclass(request.node.cls, (TestCase, TransactionTestCase))
    ):
        enable_map_plugins()
    yield
    cache.clear()
