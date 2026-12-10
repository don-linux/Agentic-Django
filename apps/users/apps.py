from importlib import import_module
from typing import override

from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.users"
    verbose_name = "Users"

    @override
    def ready(self) -> None:
        # signals.py imports models, so it loads once the registry is ready, as
        # Django's signals docs say. See docs/security.md#security-events.
        import_module(f"{self.name}.signals").connect_receivers()
        import_module(f"{self.name}.notifications").connect_receivers()
        import_module(f"{self.name}.email_claims").connect_receivers()
        import_module(f"{self.name}.session_limit").connect_receivers()
