"""
The guard of local settings: development never talks to a remote server.

What production refuses is in config/settings/env.py and core/checks.py.
"""

from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

if TYPE_CHECKING:
    from collections.abc import Mapping

# Loopback plus the service names of docker/dev/compose.yaml. A generic name such as
# "db" could be another project's.
LOCAL_NAMES = frozenset({"", "localhost", "postgres_db", "valkey"})


def assert_local_targets(targets: Mapping[str, str], *, allow_remote: bool) -> None:
    """
    Raise ImproperlyConfigured if a host or URL of `targets` is a remote server.

    DJANGO_ALLOW_REMOTE_LOCAL=true allows a hosted development database. The message
    names the variables, never the hosts. See docs/settings.md#local.
    """
    remote = [name for name, target in targets.items() if not _is_local(target)]
    if remote and not allow_remote:
        msg = (
            f"Local settings refuse the remote server in {', '.join(remote)}. If it is "
            "a development server, set DJANGO_ALLOW_REMOTE_LOCAL=true."
        )
        raise ImproperlyConfigured(msg)


def _is_local(target: str) -> bool:
    host = (urlsplit(target).hostname or "") if "://" in target else target
    if host in LOCAL_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False
