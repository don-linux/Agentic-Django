"""
Deploy checks: mistakes in a production environment that Django cannot know about.

docker/prod/start.sh and start-worker.sh run them with `check --deploy`, so a
container with one does not start. A project that means it adds the id to
SILENCED_SYSTEM_CHECKS. Messages name the variable, never its value.
See docs/security.md#deploy-checks.
"""

from __future__ import annotations

import ipaddress
from email.utils import parseaddr
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core.checks import Error, Tags, register

EXAMPLE_NAMES = (".example.com", ".example.net", ".example.org", ".localhost")
# Names that only resolve inside a private network: Docker's host, Railway, Fly.io and
# Kubernetes. A name without a dot is a Compose service.
PRIVATE_NAMES = (".internal", ".flycast", ".svc", ".local")


@register(Tags.security, deploy=True)
def check_public_names(**_: object) -> list[Error]:
    """The names that users and mail servers see are real ones."""
    mailer = settings.MAILERS["default"].get("OPTIONS", {})
    storage = settings.STORAGES["default"].get("OPTIONS", {})
    names = {
        "DJANGO_ALLOWED_HOSTS": settings.ALLOWED_HOSTS,
        "FRONTEND_URL": [urlsplit(settings.FRONTEND_URL).hostname or ""],
        "DJANGO_DEFAULT_FROM_EMAIL": [
            parseaddr(settings.DEFAULT_FROM_EMAIL)[1].rpartition("@")[2]
        ],
        # Inside a container, localhost is the container itself.
        "DJANGO_MAILER_HOST": [mailer["host"]] if "host" in mailer else [],
        # It may carry a port, or the path of the bucket.
        "DJANGO_AWS_S3_CUSTOM_DOMAIN": [
            urlsplit(f"//{storage['custom_domain']}").hostname or ""
        ]
        if storage.get("custom_domain")
        else [],
    }
    return [
        Error(
            f"{variable} needs a real name.",
            hint="Not an example domain, localhost or a '*' ('.domain' covers "
            "subdomains).",
            id="core.E001",
        )
        for variable, hosts in names.items()
        if not all(map(_is_real, hosts))
    ]


@register(Tags.security, deploy=True)
def check_encrypted_connections(**_: object) -> list[Error]:
    """Passwords and emailed codes cross a public network only over verified TLS."""
    database = settings.DATABASES["default"]
    mailer = settings.MAILERS["default"].get("OPTIONS", {})
    # Unset: a local folder, or AWS over HTTPS.
    storage = settings.STORAGES["default"].get("OPTIONS", {})
    endpoint = str(storage.get("endpoint_url") or "")
    safe = {
        "FRONTEND_URL": settings.FRONTEND_URL.startswith("https://"),
        "DATABASE_URL": database["OPTIONS"].get("sslmode") == "verify-full"
        # A host in the URL's query is an option for libpq.
        or _is_private(database["OPTIONS"].get("host") or database["HOST"]),
        "VALKEY_URL": _is_safe_url(settings.VALKEY_URL),
        "CELERY_BROKER_URL": _is_safe_url(settings.CELERY_BROKER_URL),
        "DJANGO_MAILER_USE_TLS": "host" not in mailer
        or mailer["use_tls"]
        or mailer["use_ssl"]
        or _is_private(mailer["host"]),
        "DJANGO_AWS_S3_ENDPOINT_URL": endpoint.startswith("https://")
        or _is_private(urlsplit(endpoint).hostname or ""),
    }
    return [
        Error(
            f"{variable}: the connection is not encrypted, or does not verify the "
            "server.",
            hint="See docs/deploy.md#managed-postgresql-or-valkey.",
            id="core.E002",
        )
        for variable, is_safe in safe.items()
        if not is_safe
    ]


@register(Tags.security, deploy=True)
def check_valkey_password(**_: object) -> list[Error]:
    """Whoever writes to Valkey runs code in Django: cached values are pickles."""
    if urlsplit(settings.VALKEY_URL).password:
        return []
    return [Error("VALKEY_URL has no password.", id="core.E003")]


def _is_real(host: str) -> bool:
    name = host.strip("[].").lower()
    return (
        bool(name)
        and "*" not in name
        and not f".{name}".endswith(EXAMPLE_NAMES)
        and name not in {"127.0.0.1", "::1"}
    )


def _is_private(host: str) -> bool:
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return "." not in host or host.endswith(PRIVATE_NAMES)


def _is_safe_url(url: str) -> bool:
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    is_verified = (
        parts.scheme == "rediss"
        and query.get("ssl_cert_reqs", ["required"]) == ["required"]
        and "ssl_check_hostname" not in query
    )
    return is_verified or _is_private(parts.hostname or "")
