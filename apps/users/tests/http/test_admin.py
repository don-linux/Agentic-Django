from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.contrib import admin
from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.test import Client
from django.test import RequestFactory
from django.urls import reverse

from apps.users.admin import UserAdmin
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

SESSION_URL = "/_allauth/app/v1/auth/session"
# Set by a staff member; long and unrelated to the accounts, for the validators.
NEW_PASSWORD = "staff-chosen replacement 2026"


def _messages(response: ClientResponse) -> list[tuple[int, str]]:
    return [(m.level, str(m)) for m in response.context["messages"]]


class TestUserAdmin:
    def test_search_by_name_and_email(self, admin_client: Client) -> None:
        alice = UserFactory.create(
            email="alice-search@example.com", name="Ada Lovelace"
        )
        bob = UserFactory.create(email="bob-search@example.com", name="Bob Babbage")
        url = reverse("admin:users_user_changelist")

        by_name = admin_client.get(url, data={"q": "Ada"})
        assert by_name.status_code == HTTPStatus.OK
        assert alice.email.encode() in by_name.content
        assert bob.email.encode() not in by_name.content
        # No COUNT(*) of the whole table beside the search's own.
        assert by_name.context["cl"].full_result_count is None

        by_email = admin_client.get(url, data={"q": "bob-search@example.com"})
        assert by_email.status_code == HTTPStatus.OK
        assert bob.email.encode() in by_email.content
        assert alice.email.encode() not in by_email.content

        # Prefixes only: text in the middle of a value would read every row
        # (docs/ARCHITECTURE.md#indexes).
        for middle in ("Lovelace", "search@example.com"):
            found = admin_client.get(url, data={"q": middle})
            assert alice.email.encode() not in found.content

    def test_add_creates_normalized_user_and_syncs_email_address(
        self,
        admin_client: Client,
    ) -> None:
        url = reverse("admin:users_user_add")
        response = admin_client.get(url)
        assert response.status_code == HTTPStatus.OK
        assert b"usable_password" in response.content

        response = admin_client.post(
            url,
            data={
                "email": "New-Admin@Example.com",
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        assert response.status_code == HTTPStatus.FOUND
        created = User.objects.get(email="new-admin@example.com")
        assert created.check_password(PASSWORD)
        assert EmailAddress.objects.filter(
            user=created,
            email="new-admin@example.com",
            primary=True,
            verified=True,
        ).exists()

    def test_add_refuses_another_users_verified_address(
        self, admin_client: Client
    ) -> None:
        # allauth allows one verified EmailAddress per address
        # (unique_verified_email): the form refuses it instead of a 500.
        owner = UserFactory.create(email="owner@example.com")
        EmailAddress.objects.create(
            user=owner, email="taken@example.com", primary=False, verified=True
        )
        response = admin_client.post(
            reverse("admin:users_user_add"),
            data={
                "email": "Taken@Example.com",
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        assert response.status_code == HTTPStatus.OK
        assert response.context["adminform"].form.errors["email"] == [
            "A user with this email already exists."
        ]
        assert not User.objects.filter(email="taken@example.com").exists()

    def test_add_supports_unusable_password(self, admin_client: Client) -> None:
        url = reverse("admin:users_user_add")
        response = admin_client.post(
            url,
            data={
                "email": "no-pass@example.com",
                "usable_password": "false",
            },
        )
        assert response.status_code == HTTPStatus.FOUND
        created = User.objects.get(email="no-pass@example.com")
        assert not created.has_usable_password()

    def test_change_email_replaces_primary_email_address(
        self, admin_client: Client
    ) -> None:
        target = UserFactory.create(email="old-mail@example.com", name="Target")
        EmailAddress.objects.create(
            user=target,
            email="old-mail@example.com",
            primary=True,
            verified=True,
        )
        url = reverse("admin:users_user_change", kwargs={"object_id": target.pk})
        response = admin_client.post(
            url,
            data={
                "email": "New-Mail@Example.com",
                "name": "Target",
                "is_active": "on",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
                "initial-date_joined_0": "2026-01-01",
                "initial-date_joined_1": "00:00:00",
            },
        )
        assert response.status_code == HTTPStatus.FOUND
        target.refresh_from_db()
        assert target.email == "new-mail@example.com"
        assert not EmailAddress.objects.filter(email="old-mail@example.com").exists()
        assert EmailAddress.objects.filter(
            user=target,
            email="new-mail@example.com",
            primary=True,
            verified=True,
        ).exists()


class TestUserDeactivationInAdmin:
    def test_users_cannot_be_deleted(self, admin_client: Client, user: User) -> None:
        response = admin_client.get(reverse("admin:users_user_delete", args=[user.pk]))

        assert response.status_code == HTTPStatus.FORBIDDEN
        assert User.objects.filter(pk=user.pk).exists()

    def test_change_email_promotes_an_existing_non_primary_address(
        self,
        admin_client: Client,
    ) -> None:
        target = UserFactory.create(email="old-primary@example.com", name="Target")
        EmailAddress.objects.create(
            user=target,
            email="old-primary@example.com",
            primary=True,
            verified=True,
        )
        EmailAddress.objects.create(
            user=target,
            email="secondary@example.com",
            primary=False,
            verified=False,
        )
        url = reverse("admin:users_user_change", kwargs={"object_id": target.pk})
        response = admin_client.post(
            url,
            data={
                "email": "Secondary@Example.com",
                "name": "Target",
                "is_active": "on",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
                "initial-date_joined_0": "2026-01-01",
                "initial-date_joined_1": "00:00:00",
            },
        )
        assert response.status_code == HTTPStatus.FOUND
        target.refresh_from_db()
        assert target.email == "secondary@example.com"
        assert not EmailAddress.objects.filter(email="old-primary@example.com").exists()
        promoted = EmailAddress.objects.get(user=target, email="secondary@example.com")
        assert promoted.primary is True
        # Promoting an unverified address does not verify it: only a new
        # address the admin types is created verified.
        assert promoted.verified is False

    def test_delete_selected_is_not_offered(self, admin_client: Client) -> None:
        response = admin_client.get(reverse("admin:users_user_changelist"))

        actions = [
            name for name, _ in response.context["action_form"].fields["action"].choices
        ]
        assert "delete_selected" not in actions
        assert {"deactivate_users", "reactivate_users", "sign_out_users"} <= set(
            actions
        )

    def test_deactivate_action(self, admin_client: Client, user: User) -> None:
        response = admin_client.post(
            reverse("admin:users_user_changelist"),
            {"action": "deactivate_users", "_selected_action": [user.pk]},
        )

        assert response.status_code == HTTPStatus.FOUND
        user.refresh_from_db()
        assert user.is_active is False

    def test_deactivate_action_skips_the_acting_admin(
        self, admin_client: Client, admin_user: User
    ) -> None:
        admin_client.post(
            reverse("admin:users_user_changelist"),
            {"action": "deactivate_users", "_selected_action": [admin_user.pk]},
        )

        admin_user.refresh_from_db()
        assert admin_user.is_active is True

    def test_a_superuser_is_told_only_their_own_account_was_skipped(
        self, admin_client: Client, admin_user: User, user: User
    ) -> None:
        response = admin_client.post(
            reverse("admin:users_user_changelist"),
            {
                "action": "deactivate_users",
                "_selected_action": [admin_user.pk, user.pk],
            },
            follow=True,
        )

        assert _messages(response) == [
            (messages.WARNING, "Skipped your own account."),
            (messages.SUCCESS, "Deactivated 1 user(s)."),
        ]

    def test_the_skip_is_told_under_a_status_filter_too(
        self, admin_client: Client, admin_user: User, user: User
    ) -> None:
        # Deactivated users leave the filtered list while the action runs.
        response = admin_client.post(
            reverse("admin:users_user_changelist") + "?is_active__exact=1",
            {
                "action": "deactivate_users",
                "_selected_action": [admin_user.pk, user.pk],
            },
            follow=True,
        )

        assert (messages.WARNING, "Skipped your own account.") in _messages(response)

    def test_an_action_is_in_the_history_of_the_user(
        self, admin_client: Client, admin_user: User, user: User
    ) -> None:
        admin_client.post(
            reverse("admin:users_user_changelist"),
            {"action": "deactivate_users", "_selected_action": [user.pk]},
        )

        entry = LogEntry.objects.get(object_id=str(user.pk))
        assert (entry.user, entry.get_change_message()) == (admin_user, "Deactivated.")

    def test_a_user_is_found_by_the_public_id_and_shows_it(
        self, admin_client: Client, user: User
    ) -> None:
        found = admin_client.get(
            reverse("admin:users_user_changelist"), {"q": str(user.public_id)}
        )
        page = admin_client.get(reverse("admin:users_user_change", args=[user.pk]))

        assert user.email in found.content.decode()
        assert str(user.public_id) in page.content.decode()

    def test_an_action_without_skip_self_runs_on_the_admins_own_account(
        self, admin_client: Client, admin_user: User
    ) -> None:
        inactive = [
            UserFactory.create(email=f"inactive-{n}@example.com", is_active=False)
            for n in range(2)
        ]

        response = admin_client.post(
            reverse("admin:users_user_changelist"),
            {
                "action": "reactivate_users",
                "_selected_action": [admin_user.pk, *(u.pk for u in inactive)],
            },
            follow=True,
        )

        for user in inactive:
            user.refresh_from_db()
            assert user.is_active is True
        assert _messages(response) == [(messages.SUCCESS, "Reactivated 3 user(s).")]

    def test_sign_out_action_signs_out_the_admin_too(self, client: Client) -> None:
        # Unlike deactivating, signing oneself out everywhere is allowed.
        superuser = UserFactory.create(
            email="self-sign-out@example.com",
            password=PASSWORD,
            is_staff=True,
            is_superuser=True,
        )
        client.post(
            reverse("admin:login"),
            {"username": superuser.email, "password": PASSWORD},
        )
        changelist = reverse("admin:users_user_changelist")
        assert client.get(changelist).status_code == HTTPStatus.OK

        client.post(
            changelist,
            {"action": "sign_out_users", "_selected_action": [superuser.pk]},
        )

        assert client.get(changelist).status_code == HTTPStatus.FOUND

    def test_reactivate_action(self, admin_client: Client, user: User) -> None:
        User.objects.filter(pk=user.pk).update(is_active=False)

        admin_client.post(
            reverse("admin:users_user_changelist"),
            {"action": "reactivate_users", "_selected_action": [user.pk]},
        )

        user.refresh_from_db()
        assert user.is_active is True

    def test_sign_out_action_ends_the_sessions_and_keeps_the_account(
        self, admin_client: Client
    ) -> None:
        user = verified_user("signed-out@example.com")
        token = log_in(user)
        other = Client(headers={"X-Session-Token": log_in(user)})

        admin_client.post(
            reverse("admin:users_user_changelist"),
            {"action": "sign_out_users", "_selected_action": [user.pk]},
        )

        user.refresh_from_db()
        assert user.is_active is True
        for client in (Client(headers={"X-Session-Token": token}), other):
            assert client.get(SESSION_URL).status_code in {
                HTTPStatus.UNAUTHORIZED,
                HTTPStatus.GONE,
            }
        assert log_in(user)

    def test_sign_out_action_leaves_a_superuser_to_superusers(
        self, client: Client
    ) -> None:
        boss = verified_user(
            "boss-signout@example.com", is_staff=True, is_superuser=True
        )
        staff = UserFactory.create(
            email="staff-signout@example.com", is_staff=True, is_superuser=False
        )
        staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="users", codename="change_user"
            )
        )
        token = log_in(boss)
        client.force_login(staff)

        client.post(
            reverse("admin:users_user_changelist"),
            {"action": "sign_out_users", "_selected_action": [boss.pk]},
        )

        still_in = Client(headers={"X-Session-Token": token}).get(SESSION_URL)
        assert still_in.status_code == HTTPStatus.OK


def _staff_with_view_user(email: str) -> User:
    staff = UserFactory.create(email=email, is_staff=True, is_superuser=False)
    staff.user_permissions.add(
        Permission.objects.get(content_type__app_label="users", codename="view_user")
    )
    return staff


class TestStaffWhoMayOnlyView:
    """The deactivate and reactivate actions need change_user, not view_user."""

    def test_the_actions_are_not_offered(self, client: Client) -> None:
        client.force_login(_staff_with_view_user("staff-view@example.com"))
        response = client.get(reverse("admin:users_user_changelist"))
        assert response.status_code == HTTPStatus.OK
        action_form = response.context["action_form"]
        actions = (
            {name for name, _ in action_form.fields["action"].choices}
            if action_form
            else set()
        )
        assert not {"deactivate_users", "reactivate_users"} & actions

    def test_posting_an_action_changes_nothing(self, client: Client) -> None:
        client.force_login(_staff_with_view_user("staff-view-post@example.com"))
        regular = UserFactory.create(email="regular-stays@example.com")
        client.post(
            reverse("admin:users_user_changelist"),
            {"action": "deactivate_users", "_selected_action": [regular.pk]},
        )
        regular.refresh_from_db()
        assert regular.is_active is True


# Each privilege on its own: a superuser without is_staff uses the API
# (docs/security.md#admin-permissions).
PRIVILEGE_FLAGS = ("is_staff", "is_superuser")
PRIVILEGED = [
    pytest.param(True, False, id="staff"),
    pytest.param(True, True, id="superuser"),
    pytest.param(False, True, id="superuser-without-staff"),
]


def _staff_with_change_user(email: str) -> User:
    staff = UserFactory.create(email=email, is_staff=True, is_superuser=False)
    staff.user_permissions.add(
        Permission.objects.get(content_type__app_label="users", codename="change_user")
    )
    return staff


def _change_data(user: User, **overrides: str) -> dict[str, str]:
    data = {
        "email": user.email,
        "name": user.name or "",
        "is_active": "on",
        "date_joined_0": "2026-01-01",
        "date_joined_1": "00:00:00",
        "initial-date_joined_0": "2026-01-01",
        "initial-date_joined_1": "00:00:00",
    }
    data.update(overrides)
    return data


class _AdminWithReadOnlyLastLogin(UserAdmin):
    readonly_fields = ("last_login",)


class TestStaffWithoutSuperuser:
    """Staff with change_user cannot grant privileges or touch privileged users."""

    def test_a_staff_member_keeps_the_base_read_only_fields(
        self, rf: RequestFactory
    ) -> None:
        # A project admin that declares its own read-only fields keeps them:
        # the privilege fields are added to them, never put in their place.
        model_admin = _AdminWithReadOnlyLastLogin(User, admin.site)
        request = rf.get("/")
        request.user = _staff_with_change_user("staff-base-ro@example.com")
        assert list(model_admin.get_readonly_fields(request)) == [
            "public_id",
            "last_login",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        ]
        request.user = UserFactory.create(is_staff=True, is_superuser=True)
        assert list(model_admin.get_readonly_fields(request)) == [
            "public_id",
            "last_login",
        ]

    def test_privilege_fields_are_read_only(self, client: Client) -> None:
        staff = _staff_with_change_user("staff-ro@example.com")
        target = UserFactory.create(email="target-ro@example.com")
        client.force_login(staff)

        response = client.get(
            reverse("admin:users_user_change", kwargs={"object_id": target.pk})
        )

        assert response.status_code == HTTPStatus.OK
        form_fields = response.context["adminform"].form.fields
        for name in ("is_staff", "is_superuser", "groups", "user_permissions"):
            assert name not in form_fields

    def test_cannot_promote_a_user(self, client: Client) -> None:
        staff = _staff_with_change_user("staff-promote@example.com")
        target = UserFactory.create(email="target-promote@example.com")
        client.force_login(staff)

        client.post(
            reverse("admin:users_user_change", kwargs={"object_id": target.pk}),
            data=_change_data(target, is_staff="on", is_superuser="on"),
        )

        target.refresh_from_db()
        assert target.is_staff is False
        assert target.is_superuser is False

    @pytest.mark.parametrize(PRIVILEGE_FLAGS, PRIVILEGED)
    def test_cannot_change_a_privileged_user(
        self, client: Client, *, is_staff: bool, is_superuser: bool
    ) -> None:
        staff = _staff_with_change_user("staff-change@example.com")
        target = UserFactory.create(
            email="privileged@example.com",
            is_staff=is_staff,
            is_superuser=is_superuser,
        )
        client.force_login(staff)
        url = reverse("admin:users_user_change", kwargs={"object_id": target.pk})

        response = client.post(
            url, data=_change_data(target, email="stolen@example.com")
        )

        target.refresh_from_db()
        assert target.email == "privileged@example.com"
        assert (target.is_staff, target.is_superuser) == (is_staff, is_superuser)
        assert response.status_code == HTTPStatus.FORBIDDEN

    @pytest.mark.parametrize(PRIVILEGE_FLAGS, PRIVILEGED)
    def test_cannot_set_a_privileged_users_password(
        self, client: Client, *, is_staff: bool, is_superuser: bool
    ) -> None:
        # Setting a password is a change: staff cannot take over an admin account.
        staff = _staff_with_change_user("staff-password@example.com")
        target = UserFactory.create(
            email="privileged-password@example.com",
            password=PASSWORD,
            is_staff=is_staff,
            is_superuser=is_superuser,
        )
        client.force_login(staff)

        response = client.post(
            reverse("admin:auth_user_password_change", args=[target.pk]),
            {"password1": NEW_PASSWORD, "password2": NEW_PASSWORD},
        )

        target.refresh_from_db()
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert target.check_password(PASSWORD)

    def test_cannot_promote_itself(self, client: Client) -> None:
        staff = _staff_with_change_user("staff-self@example.com")
        client.force_login(staff)

        client.post(
            reverse("admin:users_user_change", kwargs={"object_id": staff.pk}),
            data=_change_data(staff, is_superuser="on"),
        )

        staff.refresh_from_db()
        assert staff.is_superuser is False

    def test_deactivate_skips_privileged_users(self, client: Client) -> None:
        staff = _staff_with_change_user("staff-deactivate@example.com")
        superuser = UserFactory.create(
            email="super-keep@example.com", is_staff=True, is_superuser=True
        )
        other_staff = UserFactory.create(email="staff-keep@example.com", is_staff=True)
        regular = UserFactory.create(email="regular-gone@example.com")
        client.force_login(staff)

        response = client.post(
            reverse("admin:users_user_changelist"),
            {
                "action": "deactivate_users",
                "_selected_action": [superuser.pk, other_staff.pk, regular.pk],
            },
            follow=True,
        )

        for user in (superuser, other_staff, regular):
            user.refresh_from_db()
        assert superuser.is_active is True
        assert other_staff.is_active is True
        assert regular.is_active is False
        assert _messages(response) == [
            (
                messages.WARNING,
                (
                    "Skipped your own account and any staff account: only a"
                    " superuser can deactivate staff."
                ),
            ),
            (messages.SUCCESS, "Deactivated 1 user(s)."),
        ]

    def test_reactivate_skips_privileged_users(self, client: Client) -> None:
        staff = _staff_with_change_user("staff-reactivate@example.com")
        superuser = UserFactory.create(
            email="inactive-root@example.com",
            is_staff=True,
            is_superuser=True,
            is_active=False,
        )
        other_staff = UserFactory.create(
            email="inactive-staff@example.com", is_staff=True, is_active=False
        )
        # A superuser that is not staff cannot sign in to the admin, but is still
        # one only a superuser may act on.
        root_not_staff = UserFactory.create(
            email="inactive-root-not-staff@example.com",
            is_superuser=True,
            is_active=False,
        )
        regular = UserFactory.create(
            email="inactive-regular@example.com", is_active=False
        )
        client.force_login(staff)

        response = client.post(
            reverse("admin:users_user_changelist"),
            {
                "action": "reactivate_users",
                "_selected_action": [
                    superuser.pk,
                    other_staff.pk,
                    root_not_staff.pk,
                    regular.pk,
                ],
            },
            follow=True,
        )

        for user in (superuser, other_staff, root_not_staff, regular):
            user.refresh_from_db()
        assert superuser.is_active is False
        assert other_staff.is_active is False
        assert root_not_staff.is_active is False
        assert regular.is_active is True
        assert _messages(response) == [
            (
                messages.WARNING,
                "Skipped any staff account: only a superuser can reactivate staff.",
            ),
            (messages.SUCCESS, "Reactivated 1 user(s)."),
        ]

    def test_a_superuser_keeps_every_field(self, admin_client: Client) -> None:
        target = UserFactory.create(email="target-super@example.com")

        response = admin_client.get(
            reverse("admin:users_user_change", kwargs={"object_id": target.pk})
        )

        form_fields = response.context["adminform"].form.fields
        assert {"is_staff", "is_superuser", "groups", "user_permissions"} <= set(
            form_fields
        )


class TestAdminActiveFlag:
    """Unticking is_active in the change form goes through the services."""

    @staticmethod
    def _me(token: str) -> int:
        return Client().get("/api/v1/users/me/", HTTP_X_SESSION_TOKEN=token).status_code

    def test_unticking_is_active_signs_the_user_out_for_good(
        self, admin_client: Client
    ) -> None:
        password = PASSWORD
        target = UserFactory.create(
            email="form-deactivated@example.com", password=password
        )
        EmailAddress.objects.create(
            user=target, email=target.email, primary=True, verified=True
        )
        token = log_in(target, password)
        data = _change_data(target)
        del data["is_active"]

        response = admin_client.post(
            reverse("admin:users_user_change", kwargs={"object_id": target.pk}),
            data=data,
        )

        assert response.status_code == HTTPStatus.FOUND
        target.refresh_from_db()
        assert target.is_active is False
        assert self._me(token) == HTTPStatus.UNAUTHORIZED
        # Active again without the services: the session itself has ended.
        User.objects.filter(pk=target.pk).update(is_active=True)
        assert self._me(token) == HTTPStatus.UNAUTHORIZED

    def test_ticking_is_active_ends_a_session_left_from_before(
        self, admin_client: Client
    ) -> None:
        # A login that raced with the deactivation left a session behind.
        target = verified_user("form-reactivated@example.com")
        token = log_in(target)
        User.objects.filter(pk=target.pk).update(is_active=False)
        target.refresh_from_db()

        response = admin_client.post(
            reverse("admin:users_user_change", kwargs={"object_id": target.pk}),
            data=_change_data(target),
        )

        assert response.status_code == HTTPStatus.FOUND
        target.refresh_from_db()
        assert target.is_active is True
        assert self._me(token) == HTTPStatus.UNAUTHORIZED

    def test_an_admin_cannot_untick_their_own_account(
        self, admin_client: Client, admin_user: User
    ) -> None:
        data = _change_data(admin_user, is_staff="on", is_superuser="on")
        del data["is_active"]

        response = admin_client.post(
            reverse("admin:users_user_change", kwargs={"object_id": admin_user.pk}),
            data=data,
            follow=True,
        )

        admin_user.refresh_from_db()
        assert admin_user.is_active is True
        assert (
            messages.WARNING,
            "You cannot deactivate your own account.",
        ) in _messages(response)
