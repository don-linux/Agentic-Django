"""Password validators that Django does not ship."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings
from django.core.exceptions import ValidationError

if TYPE_CHECKING:
    from collections.abc import Iterable

DEFAULT_MAX_LENGTH = 256


class MaximumLengthValidator:
    """
    Refuse passwords longer than `max_length` characters.

    A password manager never needs more, and a megabyte "password" is only a way
    to make every request that hashes it heavier. The cost of each Argon2 hash
    comes from its memory setting, not from this cap (docs/security.md#passwords).
    """

    message = (
        "This password is too long. It must contain at most %(max_length)d characters."
    )
    code = "password_too_long"

    def __init__(self, max_length: int = DEFAULT_MAX_LENGTH) -> None:
        self.max_length = max_length

    def validate(self, password: str, user: object = None) -> None:
        if len(password) > self.max_length:
            raise ValidationError(
                self.message,
                code=self.code,
                params={"max_length": self.max_length},
            )

    def get_help_text(self) -> str:
        return f"Your password must contain at most {self.max_length} characters."


# Read as the letter they stand for when a password is compared with a word.
_SWAPS = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "!": "i",
        "3": "e",
        "4": "a",
        "@": "a",
        "5": "s",
        "$": "s",
        "7": "t",
    }
)
# Shorter words would refuse too many unrelated passwords.
MIN_CONTEXT_WORD_LENGTH = 4


def _fold(text: str) -> str:
    """Lowercase, read common swaps as letters and drop everything else."""
    swapped = text.casefold().translate(_SWAPS)
    return "".join(char for char in swapped if char.isalnum())


class ContextWordsValidator:
    """
    Refuse passwords that contain a word tied to this service.

    An attacker who targets this site tries its names first, with the usual
    swaps ("Pr0ject-2026!"). The words are settings.PASSWORD_CONTEXT_WORDS
    unless `words` is given; case, separators and the swaps in _SWAPS are
    ignored, and words shorter than MIN_CONTEXT_WORD_LENGTH are skipped
    (docs/security.md#passwords, ASVS 5.0 V6.2.11).
    """

    message = "This password contains the name of this service."
    code = "password_has_context_word"

    def __init__(self, words: Iterable[str] | None = None) -> None:
        source = settings.PASSWORD_CONTEXT_WORDS if words is None else words
        self.words = frozenset(
            folded
            for folded in map(_fold, source)
            if len(folded) >= MIN_CONTEXT_WORD_LENGTH
        )

    def validate(self, password: str, user: object = None) -> None:
        folded = _fold(password)
        if any(word in folded for word in self.words):
            raise ValidationError(self.message, code=self.code)

    def get_help_text(self) -> str:
        return "Your password cannot contain the name of this service."
