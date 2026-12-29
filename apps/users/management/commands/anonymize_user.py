"""
Erase one user's personal data and keep the row (docs/user-deletion.md#anonymize).

The operator's way to answer an erasure request: it runs
apps.users.services.user_anonymize, which is irreversible, after confirming the
user's email.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import TypedDict
from typing import Unpack
from typing import override

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from apps.users.models import User
from apps.users.services import user_anonymize
from core.exceptions import ApplicationError

if TYPE_CHECKING:
    from django.core.management.base import CommandParser


class Options(TypedDict):
    """What this command's arguments parse to (add_arguments below)."""

    public_id: uuid.UUID
    confirm: str
    interactive: bool


class Command(BaseCommand):
    help = (
        "Erase one user's personal data (by public id) and keep the row, after "
        "confirming the user's email. Irreversible."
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
        if options["interactive"]:
            typed = input("Type the user's email to erase their personal data: ")
        else:
            typed = options["confirm"]
        # Compared as the address is stored: an operator may paste it from a
        # message in another case, or with spaces around it.
        if User.objects.normalize_email(typed) != user.email:
            msg = "The confirmation does not match the user's email; nothing changed."
            raise CommandError(msg)
        try:
            user_anonymize(user=user)
        except ApplicationError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(self.style.SUCCESS(f"Anonymized user {user.public_id}."))
