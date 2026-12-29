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

from apps.organizations.models import Invitation, Membership, Organization, Role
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

import datetime as dt
from typing import TYPE_CHECKING

from django.db.models import F
from django.utils import timezone

from apps.organizations.models import Invitation, Membership, Organization, Role

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


INVITATION_LIFETIME = dt.timedelta(days=14)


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
from ninja import Router, Schema, Status
from ninja.pagination import paginate
from pydantic import Field

from apps.organizations.models import Invitation, Membership, Organization, Role
from apps.organizations.selectors import (
    invitation_list,
    member_list,
    organization_invitation_list,
    organization_list,
)
from apps.organizations.services import (
    invitation_accept,
    invitation_create,
    invitation_withdraw,
    member_remove,
    member_update,
    organization_create,
)
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS, ErrorSchema, InputSchema
from core.api.throttling import AnonThrottle, UserThrottle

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

from apps.organizations.models import Membership, Organization


class MembershipInline(admin.TabularInline[Membership, Organization]):
    model = Membership
    raw_id_fields = ("user",)
    extra = 0


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin[Organization]):
    list_display = ("name", "created_at")
    inlines = (MembershipInline,)
```

```diff
# config/api.py
+from apps.organizations.api.views import invitations_router
+from apps.organizations.api.views import router as organizations_router
 from apps.users.api.views import router as users_router
@@
 api.add_router("/users/", users_router)
+api.add_router("/organizations/", organizations_router)
+api.add_router("/invitations/", invitations_router)
```

```diff
# config/settings/base.py
     # An endpoint's own throttle: its scope and rate (docs/api.md#throttling).
+    "organizations.invitation": "20/day",
```

```diff
# apps/users/services.py
+from apps.organizations.services import memberships_end
 from apps.users.models import User
@@
+    memberships_end(user=user)
     user_deactivate(user=user)
     anonymous = anonymized_email(user=user)
```

```text
# templates/organizations/email/invitation_subject.txt
{% autoescape off %}Join {{ organization.name }}{% endautoescape %}
```

```text
# templates/organizations/email/invitation_message.txt
{% extends "account/email/base_message.txt" %}
{% block content %}{{ organization.name }} invites you.{% endblock content %}
```

How it fits together:

- **404 or 403.** The view looks the organization up among the caller's own: another one is a 404. The service checks the role: a member who may not is a 403.
- **An invitation carries no secret.** Nobody signs in with an address they have not verified, so the address is the proof. It stops counting after `INVITATION_LIFETIME`, or when its sender leaves or is no longer an owner. Any owner can withdraw it, or send it again.
- **The invitation email.** Complete the message ([email.md](../email.md#your-own-email)) with a link to the page of your frontend that lists the invitations.
- **Its limit.** Whoever signs up can create an organization and invite any address, and the organization's name is in the email. Keep the rate of `InvitationThrottle` low.
- **The rest of the data** has a foreign key to `Organization`. Its selector is `Order.objects.filter(organization__members=user)`, and its indexes start with `organization`.
- **Deleting an account.** The last owner of an organization with other members gets a 409 `owner_required`; when an operator runs `anonymize_user` for that person, staff first name another owner in the admin, which does not check for one. The only member of an organization may leave it: its data stays, for staff.
- Add `owner_required` to [api.md#error-codes](../api.md#error-codes).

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

```diff
# config/settings/base.py
-ACCOUNT_SIGNUP_FORM_CLASS = "apps.users.forms.SignupForm"
+ACCOUNT_SIGNUP_FORM_CLASS = "apps.organizations.forms.InvitedSignupForm"
+SIGNUP_BY_INVITATION = True
```

The template's tests sign up without an invitation:

```diff
# config/settings/test.py
 ACCOUNT_SIGNUP_ENABLED = True
+SIGNUP_BY_INVITATION = False
```

```python
# apps/organizations/tests/test_sign_up.py
from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from apps.organizations.models import Role
from apps.organizations.services import invitation_create, organization_create
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings


@pytest.mark.django_db
def test_sign_up_needs_an_invitation(client: Client, settings: Settings) -> None:
    settings.SIGNUP_BY_INVITATION = True
    owner = verified_user("owner@example.com")
    invitation_create(
        organization=organization_create(owner=owner, name="Acme"),
        email="guest@example.com",
        role=Role.MEMBER,
        by=owner,
    )

    def sign_up(email: str) -> int:
        body = {"email": email, "password": PASSWORD}
        url = "/_allauth/app/v1/auth/signup"
        return client.post(url, body, content_type="application/json").status_code

    # 401: the account exists, and its email has to be verified.
    assert [sign_up("eve@example.com"), sign_up("guest@example.com")] == [400, 401]
```

Keep `DJANGO_SIGNUP_OPEN=True`.

- Remove `organizations_create`, or any member could found an organization and invite people to it. Staff create each organization and its first owner in the admin.
- A sign-up through a social provider skips this form: check the address in `is_open_for_signup` of the `SocialAccountAdapter` too.
- Anyone can learn whether an address has an invitation; allauth limits how often they ask.

## Tests

Besides those of any endpoint:

```python
# apps/organizations/tests/factories.py
from __future__ import annotations

from factory.declarations import Sequence, SubFactory
from factory.django import DjangoModelFactory

from apps.organizations.models import Invitation, Membership, Organization, Role
from apps.users.tests.factories import UserFactory


class OrganizationFactory(DjangoModelFactory[Organization]):
    """An organization without members: add its owner with MembershipFactory."""

    name = Sequence(lambda n: f"Organization {n}")

    class Meta:
        model = Organization


class MembershipFactory(DjangoModelFactory[Membership]):
    organization = SubFactory(OrganizationFactory)
    user = SubFactory(UserFactory)
    role = Role.MEMBER

    class Meta:
        model = Membership


class InvitationFactory(DjangoModelFactory[Invitation]):
    organization = SubFactory(OrganizationFactory)
    email = Sequence(lambda n: f"guest-{n}@example.com")
    role = Role.MEMBER
    invited_by = SubFactory(UserFactory)

    class Meta:
        model = Invitation
```

```python
# apps/organizations/tests/test_organizations.py
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from django.core import mail
from django.db import connection
from django.test import Client
from django.utils import timezone

from apps.organizations.models import Invitation, Membership, Organization, Role
from apps.organizations.selectors import INVITATION_LIFETIME
from apps.organizations.services import organization_create
from apps.organizations.tests.factories import MembershipFactory
from apps.users.models import User
from apps.users.services import user_anonymize
from core.exceptions import ApplicationError
from core.tests.accounts import session_token

if TYPE_CHECKING:
    from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db


class Person:
    def __init__(self, name: str) -> None:
        email = f"{name}@example.com"
        self.client = Client(headers={"X-Session-Token": session_token(email)})
        self.user = User.objects.get(email=email)

    def invite(self, email: str, url: str) -> ClientResponse:
        body = {"email": email, "role": "member"}
        return self.client.post(
            f"{url}invitations/", body, content_type="application/json"
        )

    def accept(self, invitation: Invitation) -> int:
        url = f"/api/v1/invitations/{invitation.public_id}/accept/"
        return self.client.post(url).status_code


@pytest.fixture
def owner() -> Person:
    return Person("owner")


@pytest.fixture
def member(organization: Organization) -> Person:
    person = Person("member")
    MembershipFactory.create(organization=organization, user=person.user)
    return person


@pytest.fixture
def organization(owner: Person) -> Organization:
    return organization_create(owner=owner.user, name="Acme & Co")


@pytest.fixture
def url(organization: Organization) -> str:
    return f"/api/v1/organizations/{organization.public_id}/"


def _member_url(url: str, person: Person) -> str:
    membership = Membership.objects.get(user=person.user)
    return f"{url}members/{membership.public_id}/"


def test_a_role_decides_what_a_person_may_do(
    owner: Person, member: Person, url: str
) -> None:
    people = {"owner": owner, "member": member, "stranger": Person("stranger")}
    target = _member_url(url, member)

    answers = {
        name: (
            person.client.get(f"{url}members/").status_code,
            person.client.patch(
                target, {"role": "member"}, content_type="application/json"
            ).status_code,
        )
        for name, person in people.items()
    }

    assert answers == {
        "owner": (200, 200),
        "member": (200, 403),
        "stranger": (404, 404),
    }


def test_an_organization_with_members_keeps_an_owner(
    owner: Person, member: Person, url: str
) -> None:
    target = _member_url(url, owner)

    answers = [
        owner.client.delete(target),
        owner.client.patch(target, {"role": "member"}, content_type="application/json"),
    ]

    for answer in answers:
        assert (answer.status_code, answer.json()["code"]) == (409, "owner_required")
    with pytest.raises(ApplicationError, match="another owner"):
        user_anonymize(user=owner.user)
    # Anyone else may leave, and then the owner too.
    assert member.client.delete(_member_url(url, member)).status_code == 204
    user_anonymize(user=owner.user)
    assert not Membership.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_two_owners_cannot_remove_each_other(
    owner: Person, member: Person, url: str
) -> None:
    Membership.objects.update(role=Role.OWNER)

    def remove(pair: tuple[Person, str]) -> int:
        try:
            return pair[0].client.delete(pair[1]).status_code
        finally:
            connection.close()

    targets = [_member_url(url, member), _member_url(url, owner)]
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(remove, zip([owner, member], targets, strict=True)))

    # The second finds itself out of the organization, before or after its lock.
    assert answers.count(204) == 1
    assert set(answers) <= {204, 403, 404}
    assert Membership.objects.count() == 1


def test_an_invitation_works_once_for_its_address(
    owner: Person,
    url: str,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    guest = Person("guest")
    with django_capture_on_commit_callbacks(execute=True):
        assert owner.invite("Guest@Example.com", url).status_code == 201
    invitation = Invitation.objects.get()

    assert mail.outbox[0].subject == "[Project] Join Acme & Co"
    assert Person("stranger").accept(invitation) == 404
    assert [guest.accept(invitation), guest.accept(invitation)] == [200, 404]
    assert owner.invite("guest@example.com", url).json()["code"] == "already_exists"


@pytest.mark.parametrize("reason", ["old", "sender"])
def test_an_invitation_stops_counting(
    owner: Person, member: Person, url: str, reason: str
) -> None:
    guest = Person("guest")
    owner.invite("guest@example.com", url)
    if reason == "old":
        Invitation.objects.update(created_at=timezone.now() - INVITATION_LIFETIME)
    else:
        Membership.objects.filter(user=owner.user).update(role=Role.MEMBER)

    assert guest.client.get("/api/v1/invitations/").json()["items"] == []
    assert guest.accept(Invitation.objects.get()) == 404


def test_the_invitations_of_a_day_are_limited(owner: Person, url: str) -> None:
    answers = [owner.invite(f"{n}@example.com", url).status_code for n in range(21)]

    assert answers == [201] * 20 + [429]
```

```diff
# core/tests/test_openapi_conformance.py
+from apps.organizations.models import Organization, Role
+from apps.organizations.tests.factories import InvitationFactory, MembershipFactory
 from apps.users.models import User
@@
 CALLER = "conformance@example.com"
+
+
+def _organization(caller: User) -> Organization:
+    return (
+        Organization.objects.filter(members=caller).first()
+        or MembershipFactory.create(user=caller, role=Role.OWNER).organization
+    )
+
+
@@
     "user_id": lambda caller: str(caller.public_id),
+    "organization_id": lambda caller: str(_organization(caller).public_id),
+    "member_id": lambda caller: str(
+        MembershipFactory.create(organization=_organization(caller)).public_id
+    ),
+    "invitation_id": lambda caller: str(
+        InvitationFactory.create(
+            organization=_organization(caller), email=caller.email, invited_by=caller
+        ).public_id
+    ),
```
