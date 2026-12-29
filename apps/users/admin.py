from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import Protocol
from typing import override

from allauth.account.models import EmailAddress
from allauth.account.signals import email_confirmed
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django.contrib import admin
from django.contrib import messages
from django.contrib.auth import admin as auth_admin
from django.contrib.auth.models import PermissionsMixin
from django.db import transaction
from django.db.models import Q

from .forms import UserAdminChangeForm
from .forms import UserAdminCreationForm
from .models import User
from .services import user_deactivate
from .services import user_primary_email_sync
from .services import user_reactivate
from .services import user_sign_out

if TYPE_CHECKING:
    from django import forms
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.contrib.auth.models import AnonymousUser
    from django.db.models import QuerySet
    from django.http import HttpRequest


def _is_superuser(user: AbstractBaseUser | AnonymousUser) -> bool:
    # HttpRequest.user is AbstractBaseUser | AnonymousUser in django-stubs 6.1.3.
    # is_superuser lives on PermissionsMixin (and AnonymousUser), not on
    # AbstractBaseUser, so a type checker cannot see it on request.user.
    return isinstance(user, PermissionsMixin) and user.is_superuser


class _UserService(Protocol):
    def __call__(self, *, user: User) -> object: ...


@dataclass(frozen=True, slots=True)
class _UserAction:
    """A changelist action that calls a service once per selected user."""

    service: _UserService
    # Past tense, for the count: Deactivated 2 user(s).
    done: str
    # For the skip warning: only a superuser can deactivate staff.
    verb: str
    skip_self: bool = False


_DEACTIVATE = _UserAction(user_deactivate, "Deactivated", "deactivate", skip_self=True)
_REACTIVATE = _UserAction(user_reactivate, "Reactivated", "reactivate")
_SIGN_OUT = _UserAction(user_sign_out, "Signed out", "sign out")


@admin.register(User)
class UserAdmin(auth_admin.UserAdmin[User]):
    form = UserAdminChangeForm
    add_form = UserAdminCreationForm
    fieldsets = (
        (None, {"fields": ("public_id", "email", "password")}),
        ("Personal info", {"fields": ("name",)}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    list_display = ("email", "name", "is_active", "is_superuser")
    list_filter = ("is_active", "is_staff", "is_superuser")
    # Prefixes, not icontains: a search for "%text%" reads every row of a table
    # that grows. User.Meta.indexes backs both prefixes (docs/ARCHITECTURE.md#indexes).
    # The id is what the API and the security log call the user.
    search_fields = ("public_id__exact", "^email", "^name")
    # No COUNT(*) of the whole table on every changelist page.
    show_full_result_count = False
    actions = ("deactivate_users", "reactivate_users", "sign_out_users")
    ordering = ("id",)
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "usable_password", "password1", "password2"),
            },
        ),
    )

    @override
    @transaction.atomic
    def save_model(
        self,
        request: HttpRequest,
        obj: User,
        form: forms.ModelForm[User],
        change: bool,
    ) -> None:
        # is_active goes through the services, which also sign the user out.
        is_active_changed = change and "is_active" in form.changed_data
        wanted_active = obj.is_active
        if is_active_changed and obj.pk == request.user.pk and not wanted_active:
            obj.is_active = True
            self.message_user(
                request,
                "You cannot deactivate your own account.",
                messages.WARNING,
            )
        super().save_model(request, obj, form, change)
        if is_active_changed and obj.pk != request.user.pk:
            if wanted_active:
                user_reactivate(user=obj)
            else:
                user_deactivate(user=obj)
        if "email" in form.changed_data:
            user_primary_email_sync(user=obj)

    # Only a superuser grants or removes privileges, or touches a privileged user.
    _PRIVILEGE_FIELDS = ("is_staff", "is_superuser", "groups", "user_permissions")

    @override
    def get_readonly_fields(
        self, request: HttpRequest, obj: User | None = None
    ) -> tuple[str, ...] | list[str]:
        readonly = ["public_id", *super().get_readonly_fields(request, obj)]
        if not _is_superuser(request.user):
            readonly += [f for f in self._PRIVILEGE_FIELDS if f not in readonly]
        return readonly

    @override
    def has_change_permission(
        self, request: HttpRequest, obj: User | None = None
    ) -> bool:
        if not super().has_change_permission(request, obj):
            return False
        return (
            obj is None
            or _is_superuser(request.user)
            or not (obj.is_staff or obj.is_superuser)
        )

    # Users are deactivated or anonymized, never deleted: see
    # docs/user-deletion.md. Without delete permission the admin also
    # hides the "delete selected" action.
    @override
    def has_delete_permission(
        self, request: HttpRequest, obj: User | None = None
    ) -> bool:
        return False

    # permissions: a staff user who may only view users must not run them.
    @admin.action(description="Deactivate selected users", permissions=["change"])
    def deactivate_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        self._run_on_users(request, queryset, _DEACTIVATE)

    @admin.action(description="Reactivate selected users", permissions=["change"])
    def reactivate_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        # Reactivating signs the user out: an account already active is left alone.
        self._run_on_users(request, queryset.filter(is_active=False), _REACTIVATE)

    @admin.action(description="Sign out selected users", permissions=["change"])
    def sign_out_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        self._run_on_users(request, queryset, _SIGN_OUT)

    def _run_on_users(
        self, request: HttpRequest, queryset: QuerySet[User], action: _UserAction
    ) -> None:
        """
        Run `action` on each selected user the admin may act on.

        Only a superuser acts on staff; an action with `skip_self` never runs on
        the admin's own account. The admin is told what was skipped and why.
        """
        superuser = _is_superuser(request.user)
        # Before the loop: under a status filter the users it changes leave queryset.
        selected = queryset.count()
        targets = queryset
        if action.skip_self and request.user.pk is not None:
            targets = targets.exclude(pk=request.user.pk)
        if not superuser:
            targets = targets.exclude(is_staff=True).exclude(is_superuser=True)
        count = 0
        for user in targets:
            action.service(user=user)
            self.log_change(request, user, f"{action.done}.")
            count += 1
        if count < selected:
            skipped = ["your own account"] if action.skip_self else []
            reason = ""
            if not superuser:
                skipped.append("any staff account")
                reason = f": only a superuser can {action.verb} staff"
            self.message_user(
                request, f"Skipped {' and '.join(skipped)}{reason}.", messages.WARNING
            )
        self.message_user(request, f"{action.done} {count} user(s).", messages.SUCCESS)


# allauth registers its own admin for the session list; this one replaces it.
admin.site.unregister(UserSession)


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin[UserSession]):
    """
    allauth's session list, read-only: "Sign out selected users" ends sessions.

    allauth's admin searches user__username, which this user model does not have, and
    its delete removed the row but left the session working, with the user's IP address
    in the admin history for good. See docs/security.md#session-list.
    """

    list_display = ("user", "created_at", "last_seen_at", "ip", "user_agent")
    search_fields = ("^user__email", "=ip")

    @override
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @override
    def has_change_permission(
        self, request: HttpRequest, obj: UserSession | None = None
    ) -> bool:
        return False

    @override
    def has_delete_permission(
        self, request: HttpRequest, obj: UserSession | None = None
    ) -> bool:
        return False


# allauth registers its own admin for email addresses; this one replaces it.
admin.site.unregister(EmailAddress)


@admin.register(EmailAddress)
class EmailAddressAdmin(admin.ModelAdmin[EmailAddress]):
    """
    allauth's email addresses, read-only but for marking one as verified.

    allauth's admin edited and deleted addresses directly: changing the primary
    one left User.email on the old address, and deleting it left the user with
    no address to sign in with. The email changes on the user's page, which
    keeps the two in step (services.user_primary_email_sync).
    """

    list_display = ("email", "user", "primary", "verified")
    list_filter = ("primary", "verified")
    search_fields = ("=email", "^user__email")
    actions = ("verify_addresses",)

    @override
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @override
    def has_change_permission(
        self, request: HttpRequest, obj: EmailAddress | None = None
    ) -> bool:
        return False

    @override
    def has_delete_permission(
        self, request: HttpRequest, obj: EmailAddress | None = None
    ) -> bool:
        return False

    def has_verify_permission(self, request: HttpRequest) -> bool:
        """The model's change permission, which the read-only pages never use."""
        return super().has_change_permission(request)

    @admin.action(
        description="Mark selected addresses as verified", permissions=["verify"]
    )
    def verify_addresses(
        self, request: HttpRequest, queryset: QuerySet[EmailAddress]
    ) -> None:
        verified = 0
        refused: list[str] = []
        pending = queryset.filter(verified=False)
        if not _is_superuser(request.user):
            # An address signs in to its account and resets its password.
            staff = Q(user__is_staff=True) | Q(user__is_superuser=True)
            if pending.filter(staff).exists():
                self.message_user(
                    request,
                    "Skipped any staff address: only a superuser can verify them.",
                    messages.WARNING,
                )
            pending = pending.exclude(staff)
        for address in pending:
            # False when another account has already verified the address.
            if address.set_verified():
                email_confirmed.send(
                    sender=EmailAddress, request=request, email_address=address
                )
                # Without the address: anonymizing the user leaves this message.
                self.admin_site.get_model_admin(User).log_change(
                    request, address.user, "Verified an email address."
                )
                verified += 1
            else:
                refused.append(address.email)
        # As allauth's own action does: a refusal is never silent.
        if refused:
            taken = ", ".join(refused)
            self.message_user(
                request,
                f"Not verified, another account verified it first: {taken}.",
                messages.ERROR,
            )
        self.message_user(
            request, f"Verified {verified} address(es).", messages.SUCCESS
        )


# allauth registers its own admin for authenticators; this one replaces it.
admin.site.unregister(Authenticator)


@admin.register(Authenticator)
class AuthenticatorAdmin(admin.ModelAdmin[Authenticator]):
    """
    allauth's authenticators, read-only, and never showing the raw secret.

    allauth's admin left `data` editable, which holds the TOTP secret and the
    recovery codes. Here the change page lists only user, type and timestamps,
    and only a superuser deletes, as only a superuser acts on staff in UserAdmin.
    """

    list_display = ("user", "type", "created_at", "last_used_at")
    list_filter = ("type", "created_at", "last_used_at")
    search_fields = ("^user__email",)
    fields = ("user", "type", "created_at", "last_used_at")
    readonly_fields = ("user", "type", "created_at", "last_used_at")

    @override
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @override
    def has_change_permission(
        self, request: HttpRequest, obj: Authenticator | None = None
    ) -> bool:
        return False

    @override
    def has_delete_permission(
        self, request: HttpRequest, obj: Authenticator | None = None
    ) -> bool:
        return _is_superuser(request.user) and super().has_delete_permission(
            request, obj
        )
