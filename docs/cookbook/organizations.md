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
from django.db import transaction

from apps.organizations.models import Invitation
from apps.organizations.models import Membership
from apps.organizations.models import Organization
from apps.organizations.models import Role
from apps.users.models import User
from core.exceptions import ApplicationError


def _lock(*, organization: Organization) -> None:
    """Make role changes take turns, so two owners cannot remove each other at once."""
    Organization.objects.select_for_update().get(pk=organization.pk)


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
    _lock(organization=member.organization)
    _owner_require(organization=member.organization, user=by)
    member.role = role
    member.full_clean()
    member.save(update_fields=["role"])
    _keep_an_owner(organization_ids=[member.organization_id])
    return member


@transaction.atomic
def member_remove(*, member: Membership, by: User) -> None:
    _lock(organization=member.organization)
    # Anyone may leave.
    if member.user != by:
        _owner_require(organization=member.organization, user=by)
    member.delete()
    _keep_an_owner(organization_ids=[member.organization_id])


@transaction.atomic
def memberships_end(*, user: User) -> None:
    """Leave every organization, for user_anonymize."""
    organizations = Organization.objects.filter(memberships__user=user)
    ids = list(
        organizations.select_for_update(of=("self",))
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    user.memberships.all().delete()
    _keep_an_owner(organization_ids=ids)


@transaction.atomic
def invitation_create(
    *, organization: Organization, email: str, role: Role, by: User
) -> Invitation:
    _owner_require(organization=organization, user=by)
    # As User.email is stored, so that invitation_list finds it.
    email = User.objects.normalize_email(email)
    invitation = Invitation(organization=organization, email=email, role=role)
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
def invitation_accept(*, invitation: Invitation, user: User) -> Membership:
    deleted, _ = invitation.delete()
    if not deleted:
        # Withdrawn, or accepted by another request, since the view read it.
        msg = "Not Found"
        raise ApplicationError(msg, code="not_found", status_code=HTTPStatus.NOT_FOUND)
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

from typing import TYPE_CHECKING

from apps.organizations.models import Invitation
from apps.organizations.models import Membership
from apps.organizations.models import Organization

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


def organization_list(*, user: User) -> QuerySet[Organization]:
    return Organization.objects.filter(members=user).order_by("-id")


def member_list(*, organization: Organization) -> QuerySet[Membership]:
    return organization.memberships.select_related("user", "organization").order_by(
        "id"
    )


def invitation_list(*, user: User) -> QuerySet[Invitation]:
    """The invitations sent to the user's address, which signing up verified."""
    return (
        Invitation.objects.filter(email=user.email)
        .select_related("organization")
        .order_by("-id")
    )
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
from apps.organizations.selectors import organization_list
from apps.organizations.services import invitation_accept
from apps.organizations.services import invitation_create
from apps.organizations.services import member_remove
from apps.organizations.services import member_update
from apps.organizations.services import organization_create
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS
from core.api.schemas import ErrorSchema
from core.api.schemas import InputSchema

router = Router(tags=["organizations"])
invitations_router = Router(tags=["organizations"])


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


@router.post(
    "/{organization_id}/invitations/",
    response={201: InvitationOut, 409: ErrorSchema, **ERRORS},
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


@invitations_router.get("/", response={200: list[InvitationOut], **ERRORS})
@paginate
def invitations_list(request: UserRequest) -> QuerySet[Invitation]:
    return invitation_list(user=request.user)


@invitations_router.post(
    "/{invitation_id}/accept/",
    response={200: MemberOut, 409: ErrorSchema, **ERRORS},
)
def invitations_accept(request: UserRequest, invitation_id: UUID) -> Membership:
    invitation = get_object_or_404(
        invitation_list(user=request.user), public_id=invitation_id
    )
    return invitation_accept(invitation=invitation, user=request.user)
```

How it fits together:

- **404 or 403.** The view looks the organization up among the caller's own: another one is a 404. The service checks the role: a member who may not is a 403.
- **An invitation carries no secret.** Nobody signs in with an address they have not verified, so the address is the proof. Write `templates/organizations/email/invitation_subject.txt` and `_message.txt` ([email.md](../email.md#your-own-email)), with a link to the page of your frontend that lists them.
- **The rest of the data** has a foreign key to `Organization`. Its selector is `Order.objects.filter(organization__members=user)`, and its indexes start with `organization`.
- **Deleting an account.** Call `memberships_end(user=user)` first in `user_anonymize`, and delete the invitations to its address. The last owner of an organization with other members gets a 409 `owner_required`.
- Add `owner_required` to [api.md#error-codes](../api.md#error-codes), and mount both routers in `config/api.py`: `/organizations/` and `/invitations/`.

## Sign-up by invitation only

allauth adds the fields and checks of this form to its own sign-up ([allauth: ACCOUNT_SIGNUP_FORM_CLASS](https://docs.allauth.org/en/latest/account/configuration.html)):

```python
# apps/organizations/forms.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from django import forms
from django.conf import settings

from apps.organizations.models import Invitation

if TYPE_CHECKING:
    from django.http import HttpRequest

    from apps.users.models import User


class InvitedSignupForm(forms.Form):
    @override
    def clean(self) -> dict[str, object]:
        email = self.cleaned_data.get("email")
        invitations = Invitation.objects.filter(email=email)
        if settings.SIGNUP_BY_INVITATION and email and not invitations.exists():
            error = forms.ValidationError("No invitation.", code="not_invited")
            self.add_error("email", error)
        return self.cleaned_data

    def signup(self, request: HttpRequest, user: User) -> None:
        """Nothing to add to the user; allauth requires the method."""
```

In `config/settings/base.py`, set `ACCOUNT_SIGNUP_FORM_CLASS = "apps.organizations.forms.InvitedSignupForm"` and `SIGNUP_BY_INVITATION = True`; in `config/settings/test.py`, `SIGNUP_BY_INVITATION = False`, since the template's tests sign up without one. Keep `DJANGO_SIGNUP_OPEN=True`. Staff create the first owner in the admin.

Anyone can then learn whether an address has an invitation; allauth limits how often they ask.

Tests, besides those of any endpoint: a member gets 403 where an owner gets 200, and a stranger 404; the last owner can neither leave nor become a member; two owners who remove each other at once leave one; an invitation to another address is 404, and works once; and, in `OWNED_IDS`, `member_id` belongs to the organization of `organization_id`.
