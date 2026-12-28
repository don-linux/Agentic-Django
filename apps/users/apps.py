from importlib import import_module
from typing import override

from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.users"
    verbose_name = "Users"

    @override
    def ready(self) -> None:
        # Importing them connects their receivers; they import models, so not before
        # the registry is ready (Django: "Where should this code live?").
        for module in ("signals", "notifications", "session_limit"):
            import_module(f"{self.name}.{module}")
