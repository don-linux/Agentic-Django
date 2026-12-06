"""
The shapes of the settings Django reads as nested dicts.

Django hands each of these to code that looks keys up by name, so a misspelled
or mistyped key is a bug at startup or never. Typing them makes the checkers
refuse that. DATABASES entries are dj_database_url.DBConfig, the library's own
TypedDict of Django's database settings.
"""

from __future__ import annotations

from typing import NotRequired
from typing import TypedDict


class Storage(TypedDict):
    """One STORAGES entry: a storage class and its constructor options."""

    BACKEND: str
    OPTIONS: NotRequired[dict[str, object]]


class MailerOptions(TypedDict, total=False):
    """The OPTIONS of an SMTP entry of MAILERS (django.core.mail.backends.smtp)."""

    host: str
    port: int | None
    username: str
    password: str
    use_tls: bool
    use_ssl: bool
    timeout: int
    fail_silently: bool


class Mailer(TypedDict):
    """One MAILERS entry: an email backend and its options."""

    BACKEND: str
    OPTIONS: NotRequired[MailerOptions]


class LoggerConfig(TypedDict, total=False):
    """A logger of LOGGING, or its root."""

    handlers: list[str]
    level: str
    propagate: bool


class LoggingConfig(TypedDict):
    """LOGGING in logging.config.dictConfig's schema, version 1."""

    version: int
    disable_existing_loggers: bool
    filters: dict[str, dict[str, object]]
    formatters: dict[str, dict[str, object]]
    handlers: dict[str, dict[str, object]]
    root: LoggerConfig
    loggers: dict[str, LoggerConfig]
