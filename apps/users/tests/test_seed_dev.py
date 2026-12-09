from __future__ import annotations

import re
import sys
from http import HTTPStatus
from importlib.machinery import ModuleSpec
from io import StringIO
from types import ModuleType
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.core.management import CommandError
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from apps.users.models import User
from core.tests import credentials

if TYPE_CHECKING:
    from collections.abc import Callable

    SeedHook = Callable[[Callable[[], object]], None]

pytestmark = pytest.mark.django_db

PASSWORD = "seed-test-password"
SEED_MODULE = "apps.users.seed"


@pytest.fixture
def seed_hook(monkeypatch: pytest.MonkeyPatch) -> SeedHook:
    """Return a function that gives apps.users a seed module running `hook`."""

    def install(hook: Callable[[], object]) -> None:
        # importlib finds a module already in sys.modules by its __spec__:
        # find_spec and import_module stay the real ones for every other name.
        module = ModuleType(SEED_MODULE)
        module.__spec__ = ModuleSpec(SEED_MODULE, None)
        monkeypatch.setattr(module, "seed_dev", hook, raising=False)
        monkeypatch.setitem(sys.modules, SEED_MODULE, module)

    return install


def _seed(*args: str, **options: object) -> None:
    call_command("seed_dev", "--password", PASSWORD, *args, **options)


def _user_updates(queries: CaptureQueriesContext) -> list[set[str]]:
    """The columns each UPDATE of the users table sets, in order."""
    return [
        set(re.findall(r'"(\w+)" = ', query["sql"].split(" WHERE ")[0]))
        for query in queries.captured_queries
        if query["sql"].startswith('UPDATE "users_user" SET ')
    ]


@override_settings(DEBUG=True)
def test_the_first_seed_makes_only_the_admin_staff_and_superuser() -> None:
    _seed()

    assert sorted(User.objects.values_list("email", "is_staff", "is_superuser")) == [
        ("admin@example.com", True, True),
        ("user@example.com", False, False),
    ]


@override_settings(DEBUG=True)
def test_reseeding_saves_a_new_password_and_the_flags_in_one_update() -> None:
    _seed()
    User.objects.filter(email="user@example.com").update(
        is_staff=True, is_superuser=True
    )

    with CaptureQueriesContext(connection) as queries:
        call_command("seed_dev", "--password", credentials.PASSWORD, verbosity=0)

    user = User.objects.get(email="user@example.com")
    assert user.check_password(credentials.PASSWORD)
    assert (user.is_staff, user.is_superuser) == (False, False)
    # Only what changed is written, then the name (user_update).
    assert _user_updates(queries) == [
        {"password"},
        {"name"},
        {"password", "is_staff", "is_superuser"},
        {"name"},
    ]


@override_settings(DEBUG=True)
def test_seed_dev_is_idempotent() -> None:
    _seed()
    _seed()

    assert (
        User.objects.filter(email="admin@example.com", is_superuser=True).count() == 1
    )
    assert (
        User.objects.filter(email="user@example.com", is_superuser=False).count() == 1
    )
    verified = EmailAddress.objects.filter(verified=True, primary=True)
    assert sorted(verified.values_list("email", flat=True)) == [
        "admin@example.com",
        "user@example.com",
    ]


@override_settings(DEBUG=True)
def test_seeding_again_keeps_the_seeded_users_signed_in() -> None:
    # docs/development.md: running it again changes nothing, so a session
    # token from the first run still works after the second.
    _seed()
    token = (
        Client()
        .post(
            "/_allauth/app/v1/auth/login",
            {"email": "user@example.com", "password": PASSWORD},
            content_type="application/json",
        )
        .json()["meta"]["session_token"]
    )
    _seed()
    me = Client().get("/api/v1/users/me/", HTTP_X_SESSION_TOKEN=token)
    assert me.status_code == HTTPStatus.OK


@override_settings(DEBUG=True)
def test_seeding_reactivates_a_deactivated_seed_user() -> None:
    _seed()
    User.objects.filter(email="user@example.com").update(is_active=False)
    _seed()
    assert User.objects.get(email="user@example.com").is_active is True


def test_seed_dev_outside_debug_refuses_the_published_password() -> None:
    with pytest.raises(CommandError, match="--password"):
        call_command("seed_dev", "--allow-non-debug")

    assert not User.objects.exists()


def test_seed_dev_outside_debug_seeds_with_a_password_of_its_own() -> None:
    _seed("--allow-non-debug")

    assert User.objects.get(email="admin@example.com").check_password(PASSWORD)


@override_settings(DEBUG=True)
def test_seeded_user_can_log_in_through_allauth_headless() -> None:
    _seed()

    response = Client().post(
        "/_allauth/app/v1/auth/login",
        {"email": "user@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.OK
    token = response.json()["meta"]["session_token"]
    me = Client().get("/api/v1/users/me/", HTTP_X_SESSION_TOKEN=token)
    assert me.json()["name"] == "Dev User"


def test_seed_dev_refuses_to_run_without_debug() -> None:
    with pytest.raises(CommandError, match="DEBUG"):
        _seed()


def test_seed_dev_runs_without_debug_when_explicitly_allowed() -> None:
    _seed("--allow-non-debug")

    assert User.objects.filter(email="user@example.com").exists()


@override_settings(DEBUG=True)
def test_seed_dev_runs_app_hooks(seed_hook: SeedHook) -> None:
    calls: list[str] = []
    seed_hook(lambda: calls.append("apps.users.seed"))

    out = StringIO()

    _seed(stdout=out)

    assert calls == ["apps.users.seed"]
    # core has no seed module: only the app with a hook is reported.
    ran = [line for line in out.getvalue().splitlines() if line.startswith("Ran ")]
    assert ran == ["Ran apps.users.seed.seed_dev()"]


@override_settings(DEBUG=True)
def test_seed_dev_finds_a_mixed_case_email() -> None:
    call_command("seed_dev", verbosity=0)
    # A row stored before emails were normalized; update() skips save().
    User.objects.filter(email="user@example.com").update(email="User@Example.com")

    call_command("seed_dev", verbosity=0)

    users = list(User.objects.filter(email__iexact="user@example.com"))
    assert len(users) == 1
    assert users[0].email == "user@example.com"


@override_settings(DEBUG=True)
def test_seed_dev_verifies_and_promotes_the_seeded_address() -> None:
    user = User.objects.create_user("user@example.com", PASSWORD)
    EmailAddress.objects.create(
        user=user, email="old@example.com", primary=True, verified=True
    )
    EmailAddress.objects.create(
        user=user, email=user.email, primary=False, verified=False
    )

    _seed()

    # The same rule as the admin's email change (user_primary_email_sync).
    assert list(
        EmailAddress.objects.filter(user=user).values_list(
            "email", "primary", "verified"
        )
    ) == [("user@example.com", True, True)]


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_seed_dev_rolls_back_users_when_an_app_hook_fails(seed_hook: SeedHook) -> None:
    def boom() -> None:
        msg = "hook failed"
        raise RuntimeError(msg)

    seed_hook(boom)

    with pytest.raises(RuntimeError, match="hook failed"):
        call_command("seed_dev", "--password", PASSWORD)

    assert not User.objects.filter(email="admin@example.com").exists()
    assert not User.objects.filter(email="user@example.com").exists()
