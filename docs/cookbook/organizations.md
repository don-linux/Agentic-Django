# Organizations, roles and invitations

Several customers share one installation, and each sees only its own data. A user belongs to organizations with a role, an owner manages them, and people join by invitation.

```python
# apps/organizations/models.py
from __future__ import annotations

from typing import override

from django.conf import settings
from django.db import models

from core.models import BaseModel


class Role(models.TextChoices):
    OWNER = "owner"
    MEMBER = "member"


class Organization(BaseModel):
    name = models.CharField(max_length=100)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Membership", related_name="organizations"
    )

    @override
    def __str__(self) -> str:
        return self.name


class Membership(BaseModel):
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships"
    )
    role = models.CharField(max_length=10, choices=Role)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"], name="organizations_member_uniq"
            )
        ]

    @override
    def __str__(self) -> str:
        return f"{self.organization_id}: {self.user_id} ({self.role})"


class Invitation(BaseModel):
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="invitations"
    )
    email = models.EmailField()
    role = models.CharField(max_length=10, choices=Role)
    # It counts only while this person owns the organization (invitation_list).
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email", "organization"], name="organizations_invite_uniq"
            )
        ]

    @override
    def __str__(self) -> str:
        return f"{self.organization_id}: {self.role}"
```

```python
# apps/organizations/services.py
from __future__ import annotations

from functools import partial
from http import HTTPStatus

from allauth.account.adapter import get_adapter
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.organizations.models import Invitation
from apps.organizations.models import Membership
from apps.organizations.models import Organization
from apps.organizations.models import Role
from apps.organizations.selectors import invitation_list
from apps.users.models import User
from core.exceptions import ApplicationError


def _lock(*, organization: Organization) -> None:
    """Changes to an organization take turns: two owners cannot remove each other."""
    Organization.objects.select_for_update(no_key=True).get(pk=organization.pk)


def _not_found() -> ApplicationError:
    """Another request removed the row after the view read it."""
    return ApplicationError(
        "Not Found", code="not_found", status_code=HTTPStatus.NOT_FOUND
    )


def _member_lock(*, member: Membership) -> Membership:
    """The member as it is once this change has its turn."""
    _lock(organization=member.organization)
    members = member.organization.memberships.select_related("user", "organization")
    current = members.filter(pk=member.pk).first()
    if current is None:
        raise _not_found()
    return current


def _owner_require(*, organization: Organization, user: User) -> None:
    if not organization.memberships.filter(user=user, role=Role.OWNER).exists():
        msg = "Only an owner of the organization can do this."
        raise ApplicationError(
            msg, code="permission_denied", status_code=HTTPStatus.FORBIDDEN
        )


def _keep_an_owner(*, organization_ids: list[int]) -> None:
    ownerless = Organization.objects.filter(
        pk__in=organization_ids, members__isnull=False
    ).exclude(memberships__role=Role.OWNER)
    if ownerless.exists():
        msg = "Name another owner first."
        raise ApplicationError(msg, code="owner_required")


@transaction.atomic
def organization_create(*, owner: User, name: str) -> Organization:
    organization = Organization(name=name)
    organization.full_clean()
    organization.save()
    organization.memberships.create(user=owner, role=Role.OWNER)
    return organization


@transaction.atomic
def member_update(*, member: Membership, role: Role, by: User) -> Membership:
    member = _member_lock(member=member)
    _owner_require(organization=member.organization, user=by)
    member.role = role
    member.full_clean()
    member.save(update_fields=["role"])
    _keep_an_owner(organization_ids=[member.organization_id])
    return member


@transaction.atomic
def member_remove(*, member: Membership, by: User) -> None:
    member = _member_lock(member=member)
    # Anyone may leave.
    if member.user != by:
        _owner_require(organization=member.organization, user=by)
    member.delete()
    if member.role == Role.OWNER:
        _keep_an_owner(organization_ids=[member.organization_id])


@transaction.atomic
def memberships_end(*, user: User) -> None:
    """Leave every organization, first of all in user_anonymize."""
    organizations = Organization.objects.filter(memberships__user=user)
    list(organizations.select_for_update(of=("self",), no_key=True).order_by("pk"))
    owned = user.memberships.filter(role=Role.OWNER)
    ids = list(owned.values_list("organization_id", flat=True))
    user.memberships.all().delete()
    Invitation.objects.filter(Q(email=user.email) | Q(invited_by=user)).delete()
    _keep_an_owner(organization_ids=ids)


@transaction.atomic
def invitation_create(
    *, organization: Organization, email: str, role: Role, by: User
) -> Invitation:
    _lock(organization=organization)
    _owner_require(organization=organization, user=by)
    # As sign-up stores it, so that invitation_list finds it. It also refuses an address
    # that the mail server would, after the commit.
    try:
        email = get_adapter().clean_email(email)
    except ValidationError as error:
        raise ValidationError({"email": error}) from error
    if organization.members.filter(email=email).exists():
        msg = "This person is already a member."
        raise ApplicationError(msg, code="already_exists")
    # Inviting again sends the email again.
    organization.invitations.filter(email=email).delete()
    invitation = Invitation(
        organization=organization, email=email, role=role, invited_by=by
    )
    invitation.full_clean()
    invitation.save()
    transaction.on_commit(
        partial(
            get_adapter().send_mail,
            "organizations/email/invitation",
            email,
            {"organization": organization},
        )
    )
    return invitation


@transaction.atomic
def invitation_withdraw(*, invitation: Invitation, by: User) -> None:
    _lock(organization=invitation.organization)
    _owner_require(organization=invitation.organization, user=by)
    invitation.delete()


@transaction.atomic
def invitation_accept(*, invitation: Invitation, user: User) -> Membership:
    _lock(organization=invitation.organization)
    if not invitation_list(email=user.email).filter(pk=invitation.pk).exists():
        raise _not_found()
    invitation.delete()
    member = Membership(
        organization=invitation.organization, user=user, role=invitation.role
    )
    member.full_clean()
    member.save()
    return member
```

```python
# apps/organizations/selectors.py
from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from django.db.models import F
from django.utils import timezone

from apps.organizations.models import Invitation
from apps.organizations.models import Membership
from apps.organizations.models import Organization
from apps.organizations.models import Role

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


INVITATION_LIFETIME = datetime.timedelta(days=14)


def organization_list(*, user: User) -> QuerySet[Organization]:
    return Organization.objects.filter(members=user).order_by("-id")


def member_list(*, organization: Organization) -> QuerySet[Membership]:
    return organization.memberships.select_related("user", "organization").order_by(
        "id"
    )


def invitation_list(*, email: str) -> QuerySet[Invitation]:
    """The recent invitations to an address whose sender still owns the organization."""
    return (
        Invitation.objects.filter(
            email=email,
            created_at__gt=timezone.now() - INVITATION_LIFETIME,
            organization__memberships__user=F("invited_by"),
            organization__memberships__role=Role.OWNER,
        )
        .select_related("organization")
        .order_by("-id")
    )


def organization_invitation_list(*, organization: Organization) -> QuerySet[Invitation]:
    return organization.invitations.select_related("organization").order_by("id")
```

```python
# apps/organizations/api/views.py
from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja import Schema
from ninja import Status
from ninja.pagination import paginate
from pydantic import Field

from apps.organizations.models import Invitation
from apps.organizations.models import Membership
from apps.organizations.models import Organization
from apps.organizations.models import Role
from apps.organizations.selectors import invitation_list
from apps.organizations.selectors import member_list
from apps.organizations.selectors import organization_invitation_list
from apps.organizations.selectors import organization_list
from apps.organizations.services import invitation_accept
from apps.organizations.services import invitation_create
from apps.organizations.services import invitation_withdraw
from apps.organizations.services import member_remove
from apps.organizations.services import member_update
from apps.organizations.services import organization_create
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS
from core.api.schemas import ErrorSchema
from core.api.schemas import InputSchema
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle

router = Router(tags=["organizations"])
invitations_router = Router(tags=["organizations"])


class InvitationThrottle(UserThrottle):
    scope = "organizations.invitation"


class OrganizationOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    name: str


class OrganizationIn(InputSchema):
    name: str = Field(min_length=1, max_length=100)


class MemberOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    email: str = Field(validation_alias="user.email")
    role: Role


class MemberUpdateIn(InputSchema):
    role: Role


class InvitationOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    organization: OrganizationOut
    role: Role


class SentInvitationOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    email: str
    role: Role


class InvitationIn(InputSchema):
    email: str = Field(max_length=254)
    role: Role


def _organization(request: UserRequest, organization_id: UUID) -> Organization:
    # Its members only: for anyone else it does not exist.
    organizations = organization_list(user=request.user)
    return get_object_or_404(organizations, public_id=organization_id)


@router.get("/", response={200: list[OrganizationOut], **ERRORS})
@paginate
def organizations_list(request: UserRequest) -> QuerySet[Organization]:
    return organization_list(user=request.user)


@router.post("/", response={201: OrganizationOut, **ERRORS})
def organizations_create(
    request: UserRequest, body: OrganizationIn
) -> Status[Organization]:
    return Status(201, organization_create(owner=request.user, name=body.name))


@router.get("/{organization_id}/members/", response={200: list[MemberOut], **ERRORS})
@paginate
def organizations_members_list(
    request: UserRequest, organization_id: UUID
) -> QuerySet[Membership]:
    return member_list(organization=_organization(request, organization_id))


@router.patch(
    "/{organization_id}/members/{member_id}/",
    response={200: MemberOut, 409: ErrorSchema, **ERRORS},
)
def organizations_members_update(
    request: UserRequest, organization_id: UUID, member_id: UUID, body: MemberUpdateIn
) -> Membership:
    members = member_list(organization=_organization(request, organization_id))
    member = get_object_or_404(members, public_id=member_id)
    return member_update(member=member, role=body.role, by=request.user)


@router.delete(
    "/{organization_id}/members/{member_id}/",
    response={204: None, 409: ErrorSchema, **ERRORS},
)
def organizations_members_remove(
    request: UserRequest, organization_id: UUID, member_id: UUID
) -> Status[None]:
    members = member_list(organization=_organization(request, organization_id))
    member_remove(
        member=get_object_or_404(members, public_id=member_id), by=request.user
    )
    return Status(204, None)


@router.get(
    "/{organization_id}/invitations/", response={200: list[SentInvitationOut], **ERRORS}
)
@paginate
def organizations_invitations_list(
    request: UserRequest, organization_id: UUID
) -> QuerySet[Invitation]:
    return organization_invitation_list(
        organization=_organization(request, organization_id)
    )


@router.post(
    "/{organization_id}/invitations/",
    response={201: SentInvitationOut, 409: ErrorSchema, **ERRORS},
    throttle=[AnonThrottle(), UserThrottle(), InvitationThrottle()],
)
def organizations_invitations_create(
    request: UserRequest, organization_id: UUID, body: InvitationIn
) -> Status[Invitation]:
    organization = _organization(request, organization_id)
    return Status(
        201,
        invitation_create(
            organization=organization, email=body.email, role=body.role, by=request.user
        ),
    )


@router.delete(
    "/{organization_id}/invitations/{invitation_id}/", response={204: None, **ERRORS}
)
def organizations_invitations_withdraw(
    request: UserRequest, organization_id: UUID, invitation_id: UUID
) -> Status[None]:
    invitations = organization_invitation_list(
        organization=_organization(request, organization_id)
    )
    invitation = get_object_or_404(invitations, public_id=invitation_id)
    invitation_withdraw(invitation=invitation, by=request.user)
    return Status(204, None)


@invitations_router.get("/", response={200: list[InvitationOut], **ERRORS})
@paginate
def invitations_list(request: UserRequest) -> QuerySet[Invitation]:
    return invitation_list(email=request.user.email)


@invitations_router.post(
    "/{invitation_id}/accept/",
    response={200: MemberOut, 409: ErrorSchema, **ERRORS},
)
def invitations_accept(request: UserRequest, invitation_id: UUID) -> Membership:
    invitation = get_object_or_404(
        invitation_list(email=request.user.email), public_id=invitation_id
    )
    return invitation_accept(invitation=invitation, user=request.user)
```

```python
# apps/organizations/admin.py
from __future__ import annotations

from django.contrib import admin

from apps.organizations.models import Membership
from apps.organizations.models import Organization


class MembershipInline(admin.TabularInline[Membership, Organization]):
    model = Membership
    raw_id_fields = ("user",)
    extra = 0


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin[Organization]):
    list_display = ("name", "created_at")
    inlines = (MembershipInline,)
```

How it fits together:

- **404 or 403.** The view looks the organization up among the caller's own: another one is a 404. The service checks the role: a member who may not is a 403.
- **An invitation carries no secret.** Nobody signs in with an address they have not verified, so the address is the proof. It stops counting after `INVITATION_LIFETIME`, or when its sender leaves or is no longer an owner. Any owner can withdraw it, or send it again.
- **The invitation email.** Write `templates/organizations/email/invitation_subject.txt` and `_message.txt` ([email.md](../email.md#your-own-email)), with a link to the page of your frontend that lists the invitations.
- **Its limit.** Whoever signs up can create an organization and invite any address, and the organization's name is in the email. Give the throttle a low rate in `NINJA_DEFAULT_THROTTLE_RATES`: `"organizations.invitation": "20/day"`.
- **The rest of the data** has a foreign key to `Organization`. Its selector is `Order.objects.filter(organization__members=user)`, and its indexes start with `organization`.
- **Deleting an account.** Call `memberships_end(user=user)` first in `user_anonymize`. The last owner of an organization with other members gets a 409 `owner_required`; when an operator runs `anonymize_user` for that person, staff first name another owner in the admin, which does not check for one. The only member of an organization may leave it: its data stays, for staff.
- Add `owner_required` to [api.md#error-codes](../api.md#error-codes), and mount both routers in `config/api.py`: `/organizations/` and `/invitations/`.

## Sign-up by invitation only

allauth adds the fields and checks of this form to its own sign-up ([allauth: ACCOUNT_SIGNUP_FORM_CLASS](https://docs.allauth.org/en/latest/account/configuration.html)):

```python
# apps/organizations/forms.py
from __future__ import annotations

from typing import override

from django import forms
from django.conf import settings

from apps.organizations.selectors import invitation_list
from apps.users.forms import SignupForm


class InvitedSignupForm(SignupForm):
    @override
    def clean(self) -> dict[str, object]:
        email = self.cleaned_data.get("email")
        if (
            settings.SIGNUP_BY_INVITATION
            and email
            and not invitation_list(email=email).exists()
        ):
            error = forms.ValidationError("No invitation.", code="not_invited")
            self.add_error("email", error)
        return super().clean()
```

In `config/settings/base.py`, set `ACCOUNT_SIGNUP_FORM_CLASS = "apps.organizations.forms.InvitedSignupForm"` and `SIGNUP_BY_INVITATION = True`; in `config/settings/test.py`, `SIGNUP_BY_INVITATION = False`, since the template's tests sign up without one. Keep `DJANGO_SIGNUP_OPEN=True`.

- Remove `organizations_create`, or any member could found an organization and invite people to it. Staff create each organization and its first owner in the admin.
- A sign-up through a social provider skips this form: check the address in `is_open_for_signup` of the `SocialAccountAdapter` too.
- Anyone can learn whether an address has an invitation; allauth limits how often they ask.

Tests, besides those of any endpoint: a member gets 403 where an owner gets 200, and a stranger 404; the last owner of an organization with other members can neither leave nor become a member; two owners who remove each other at once leave one; an invitation to another address, an old one, or one whose sender is no longer an owner, is 404, and one works once; the call past the throttle is 429; and, in `OWNED_IDS`, `member_id` belongs to the organization of `organization_id`.
