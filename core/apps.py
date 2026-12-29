from importlib import import_module
from typing import override

from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    @override
    def ready(self) -> None:
        import_module(f"{self.name}.checks")
        # Importing it connects its receiver; it imports allauth, which needs the app
        # registry. See docs/security.md#session-lifetime.
        import_module(f"{self.name}.sessions")
