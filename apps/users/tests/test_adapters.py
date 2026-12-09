from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING
from typing import Any

import pytest
from allauth.account.adapter import DefaultAccountAdapter
from allauth.headless.adapter import get_adapter
from django.test import override_settings

from apps.users.adapters import AccountAdapter
from apps.users.adapters import HeadlessAdapter
from apps.users.models import User
from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from django.test import RequestFactory


@pytest.mark.parametrize("allowed", [True, False])
def test_account_signup_follows_registration_setting(
    rf: RequestFactory,
    *,
    allowed: bool,
) -> None:
    with override_settings(SIGNUP_OPEN=allowed):
        assert AccountAdapter().is_open_for_signup(rf.get("/")) is allowed


def test_the_headless_user_id_is_documented_as_a_uuid_string() -> None:
    user_dataclass = get_adapter().get_user_dataclass()
    [id_field] = [f for f in dataclasses.fields(user_dataclass) if f.name == "id"]

    assert id_field.type == str | None
    assert id_field.metadata["description"] == "The public user ID (UUID)."
    assert "example" in id_field.metadata


def _documented(
    fields: tuple[dataclasses.Field[Any], ...],
) -> dict[str, dict[str, Any]]:
    """Each field's metadata but the id's, which the template rewrites."""
    return {field.name: dict(field.metadata) for field in fields if field.name != "id"}


@pytest.mark.django_db
def test_the_headless_user_id_is_none_until_the_user_is_saved() -> None:
    unsaved = User(email="unsaved@example.com", name="Draft")

    assert HeadlessAdapter().user_as_dataclass(unsaved).id is None


PHONE = "+525512345678"


@pytest.mark.django_db
def test_the_adapter_stores_and_finds_no_phone() -> None:
    adapter = AccountAdapter()
    user = UserFactory.create()

    assert adapter.get_phone(user) is None
    assert adapter.get_user_by_phone(PHONE) is None
    for call in (
        lambda: adapter.set_phone(user, PHONE, verified=True),
        lambda: adapter.set_phone_verified(user, PHONE),
        lambda: adapter.send_verification_code_sms(user, PHONE, "123456"),
    ):
        with pytest.raises(NotImplementedError, match=r"docs/auth/phone\.md"):
            call()


def test_the_email_signature_defaults_give_way_to_what_allauth_put_in_the_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[dict[str, object]] = []

    def capture(
        _adapter: DefaultAccountAdapter,
        _template_prefix: str,
        _email: str,
        context: dict[str, object],
    ) -> None:
        seen.append(context)

    monkeypatch.setattr(DefaultAccountAdapter, "send_mail", capture)

    AccountAdapter().send_mail("account/email/any", "a@example.com", {})
    AccountAdapter().send_mail(
        "account/email/any", "a@example.com", {"frontend_url": "https://allauth.test"}
    )

    defaults, given = seen
    assert defaults["frontend_url"] == "http://localhost:3000"
    assert defaults["email_signature_name"] == "Project"
    assert given["frontend_url"] == "https://allauth.test"
    assert given["email_signature_name"] == "Project"
