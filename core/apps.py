from importlib import import_module
from typing import override

from django.apps import AppConfig
from django.contrib.auth.signals import user_logged_in


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    @override
    def ready(self) -> None:
        # Every login starts the session limits; core.sessions imports allauth,
        # which needs the app registry. See docs/security.md#session-lifetime.
        sessions = import_module(f"{self.name}.sessions")
        user_logged_in.connect(
            sessions.start_clock_on_login, dispatch_uid=sessions.__name__
        )
