"""
Permanently delete one user and every row that cascades from it.

The only code path that removes a user row: User.delete() and the user
queryset's delete() refuse (docs/user-deletion/hard-delete.md). Prefer
anonymizing; this is for test accounts and mistakes, run by an operator.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import TypedDict
from typing import Unpack
from typing import override

from allauth.usersessions.models import UserSession
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import router
from django.db import transaction
from django.db.models import ProtectedError
from django.db.models import RestrictedError

from apps.users.models import User
from apps.users.services import anonymized_email
from apps.users.services import user_deactivate
from apps.users.services import user_scrub_admin_history

if TYPE_CHECKING:
    from django.core.management.base import CommandParser

    from apps.users.managers import UserQuerySet


# The sign-out deletes these rows before the user goes, so they are listed in
# the preview but never compared: a login since then changes them, not the data.
SESSIONS = UserSession._meta.label


class Options(TypedDict):
    """What this command's arguments parse to (add_arguments below)."""

    public_id: uuid.UUID
    confirm: str
    interactive: bool


class Command(BaseCommand):
    help = (
        "Permanently delete one user (by public id) and everything that cascades "
        "from it, after confirming the user's email."
    )

    @override
    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("public_id", type=uuid.UUID)
        parser.add_argument(
            "--confirm",
            metavar="EMAIL",
            default="",
            help="The user's email, required with --noinput.",
        )
        parser.add_argument(
            "--noinput",
            "--no-input",
            action="store_false",
            dest="interactive",
            help="Do not prompt; --confirm must match the user's email.",
        )

    @override
    def handle(self, *args: object, **options: Unpack[Options]) -> None:
        try:
            user = User.objects.get(public_id=options["public_id"])
        except User.DoesNotExist:
            msg = "No user has that public id."
            raise CommandError(msg) from None
        users = User.objects.get_queryset().filter(pk=user.pk)
        using = router.db_for_write(User)

        try:
            preview = _rehearse(users, using=using)
        except (ProtectedError, RestrictedError) as exc:
            # PROTECT and RESTRICT foreign keys both keep the user: delete
            # those rows first (docs/user-deletion/hard-delete.md).
            msg = f"Rows that protect this user must go first: {exc.args[0]}"
            raise CommandError(msg) from exc
        self.stdout.write(f"Deleting {user.email} also deletes:")
        for label, count in sorted(preview.items()):
            self.stdout.write(f"  {label}: {count}")

        if options["interactive"]:
            typed = input("Type the user's email to delete them for good: ")
        else:
            typed = options["confirm"]
        # Compared as the address is stored: an operator may paste it from a
        # message in another case, or with spaces around it.
        if User.objects.normalize_email(typed) != user.email:
            msg = "The confirmation does not match the user's email; nothing deleted."
            raise CommandError(msg)

        with transaction.atomic(using=using):
            # Signs the user out everywhere and drops cached copies first.
            user_deactivate(user=user)
            # Rows other admins wrote about the user survive the delete.
            user_scrub_admin_history(user=user, label=anonymized_email(user=user))
            _, deleted = users.hard_delete()
            if _without_sessions(deleted) != _without_sessions(preview):
                # The operator confirmed the preview, not these rows.
                msg = "The rows to delete changed after the preview; nothing deleted."
                raise CommandError(msg)
        self.stdout.write(self.style.SUCCESS(f"Deleted user {user.public_id}."))


def _without_sessions(counts: dict[str, int]) -> dict[str, int]:
    return {label: count for label, count in counts.items() if label != SESSIONS}


def _rehearse(users: UserQuerySet, *, using: str) -> dict[str, int]:
    """
    Return what users.hard_delete() deletes, per model label, and keep it all.

    The delete runs in a transaction that rolls back. pre_delete and post_delete
    receivers run too: what they do outside the database waits for
    transaction.on_commit, which never comes here.
    """
    with transaction.atomic(using=using):
        _, deleted = users.hard_delete()
        transaction.set_rollback(True, using=using)
    return deleted
