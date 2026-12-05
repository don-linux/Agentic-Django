# Admin audit log

Use it in any back office where staff change data that must be traceable: who changed what, from what to what, and why. Django's `admin.LogEntry` stores a free-text message without the reason or the old and new values, and it covers neither custom admin actions nor services. The log builds on the append-only recipe above, because its rows are never changed.

## Model

```python
# apps/audit/models.py
from typing import TYPE_CHECKING

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

from core.models import AppendOnlyModel

if TYPE_CHECKING:
    from django.db.models.expressions import Combinable

    from apps.users.models import User

    # {"field": [old, new]}, as the JSON encoder writes the values.
    type Changes = dict[str, list[object]]
    type _IpIn = str | int | Combinable | None


class AdminAuditLog(AppendOnlyModel):
    actor: models.ForeignKey[User | Combinable, User] = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    # snake_case codes the project defines: user_created, user_changed, ...
    action: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=64
    )
    target_content_type: models.ForeignKey[ContentType | Combinable, ContentType] = (
        models.ForeignKey(ContentType, on_delete=models.PROTECT, related_name="+")
    )
    target_object_id: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=64
    )
    changes: models.JSONField[Changes | Combinable, Changes] = models.JSONField(
        default=dict, blank=True, encoder=DjangoJSONEncoder
    )
    reason: models.TextField[str | Combinable, str] = models.TextField(blank=True)
    ip_address: models.GenericIPAddressField[_IpIn, str | None] = (
        models.GenericIPAddressField(null=True, blank=True)
    )

    class Meta(AppendOnlyModel.Meta):
        indexes = [
            models.Index(
                fields=["target_content_type", "target_object_id", "created_at"],
                name="audit_log_target_idx",
            ),
            models.Index(fields=["actor", "created_at"], name="audit_log_actor_idx"),
        ]
```

Its initial migration ends with `append_only_trigger("audit_adminauditlog")`. `target_object_id` is the primary key as text, which fits integer and UUID keys alike. The log is admin-only and never leaves the server, so the pk is not exposed by the API.

## Service

```python
# apps/audit/services.py
from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from apps.audit.models import AdminAuditLog

if TYPE_CHECKING:
    from django.db import models

    from apps.users.models import User


@dataclass(frozen=True)
class Actor:
    """Who made the change, and from which client IP when it is known."""

    user: User
    ip_address: str | None = None


@transaction.atomic
def audit_log_record(
    *,
    actor: Actor,
    action: str,
    target: models.Model,
    changes: dict[str, list[object]] | None = None,
    reason: str = "",
) -> AdminAuditLog:
    """Write one audit row; inside the caller's transaction it is a savepoint."""
    entry = AdminAuditLog(
        actor=actor.user,
        action=action,
        target_content_type=ContentType.objects.get_for_model(target),
        target_object_id=str(target.pk),
        changes=changes or {},
        reason=reason,
        ip_address=actor.ip_address,
    )
    entry.full_clean()
    entry.save()
    return entry
```

## Admin

```python
# apps/audit/admin.py
from typing import TYPE_CHECKING
from typing import override

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import models

from apps.audit.models import AdminAuditLog
from apps.audit.services import Actor
from apps.audit.services import audit_log_record
from apps.users.models import User
from core.admin import AppendOnlyAdmin
from core.net import get_client_ip

if TYPE_CHECKING:
    from django import forms
    from django.db.models import QuerySet
    from django.http import HttpRequest


def _jsonable(value: object) -> object:
    """Model instances and querysets become primary keys; the encoder does the rest."""
    if isinstance(value, models.Model):
        return str(value.pk)
    if isinstance(value, models.QuerySet):
        return sorted(str(pk) for pk in value.values_list("pk", flat=True))
    if isinstance(value, list | tuple):
        # A many-to-many field's initial value is a list of instances.
        return sorted(str(_jsonable(item)) for item in value)
    return value


def audit_actor(request: HttpRequest) -> Actor:
    """The staff user of an admin request, and the client IP."""
    # The admin site lets only an active staff user in.
    if not isinstance(request.user, User):
        raise PermissionDenied
    # The trusted-proxy rule shared with throttling and django-axes.
    return Actor(user=request.user, ip_address=get_client_ip(request) or None)


class AuditedAdmin[M: models.Model](../admin.ModelAdmin[M]):
    """Record every create, change and delete made through this admin."""

    # Never stored, not even as old and new values. password1 and password2 are
    # the fields of UserAdmin's add form.
    audit_exclude_fields: tuple[str, ...] = ("password", "password1", "password2")

    @override
    def save_model(
        self, request: HttpRequest, obj: M, form: forms.ModelForm[M], change: bool
    ) -> None:
        super().save_model(request, obj, form, change)
        changes = {
            name: [
                _jsonable(form.initial.get(name)),
                _jsonable(form.cleaned_data.get(name)),
            ]
            for name in form.changed_data
            if name not in self.audit_exclude_fields
        }
        verb = "changed" if change else "created"
        audit_log_record(
            actor=audit_actor(request),
            action=f"{type(obj).__name__.lower()}_{verb}",
            target=obj,
            changes=changes,
        )

    @override
    def delete_model(self, request: HttpRequest, obj: M) -> None:
        # Recorded first: the target's id is still known.
        self._record_delete(request, obj)
        super().delete_model(request, obj)

    @override
    def delete_queryset(self, request: HttpRequest, queryset: QuerySet[M]) -> None:
        # "Delete selected" bypasses delete_model.
        for obj in queryset:
            self._record_delete(request, obj)
        super().delete_queryset(request, queryset)

    def _record_delete(self, request: HttpRequest, obj: M) -> None:
        audit_log_record(
            actor=audit_actor(request),
            action=f"{type(obj).__name__.lower()}_deleted",
            target=obj,
            changes={},
        )


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(AppendOnlyAdmin[AdminAuditLog]):
    list_display = [
        "created_at",
        "actor",
        "action",
        "target_content_type",
        "target_object_id",
    ]
    list_filter = ["action"]
    list_select_related = ["actor", "target_content_type"]
    search_fields = ["target_object_id"]
    show_full_result_count = False
```

The admin runs `save_model` inside the change view's transaction, so the row and its audit entry commit or roll back together. An audited model's admin derives from `AuditedAdmin` (`class OrderAdmin(AuditedAdmin[Order])`), first when it has other bases. Password changes go through `UserAdmin.user_change_password`, not `save_model`: record `user_password_changed` there if the project needs it.

Admin actions record one row per object, and keep their own guards. For the template's `UserAdmin`:

```python
# apps/users/admin.py
from apps.audit.admin import AuditedAdmin
from apps.audit.admin import audit_actor
from apps.audit.services import audit_log_record


@admin.register(User)
class UserAdmin(AuditedAdmin[User], auth_admin.UserAdmin):
    ...

    # permissions: a staff user who may only view users must not run them.
    @admin.action(description="Deactivate selected users", permissions=["change"])
    def deactivate_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        others = queryset.exclude(pk=request.user.pk) if request.user.pk else queryset
        if not _is_superuser(request.user):
            others = others.exclude(is_staff=True).exclude(is_superuser=True)
        count = 0
        for user in others:
            user_deactivate(user=user)
            audit_log_record(
                actor=audit_actor(request), action="user_deactivated", target=user
            )
            count += 1
        ...  # the messages stay as they are
        # reactivate_users does the same with user_reactivate and "user_reactivated".
```

## Test checklist

- Creating or changing an object in the admin writes one row with the right `action` and diff, and no password field.
- An admin action writes one row per object.
- Audit rows cannot be updated or deleted: ORM, admin and raw SQL (the append-only checklist).

When the project adopts it, add this rule to its AGENTS.md: "Every admin write and privileged service writes an `AdminAuditLog` row in the same transaction."
