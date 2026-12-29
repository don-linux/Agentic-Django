"""The error-report filter: hide every setting that can carry a credential."""

from __future__ import annotations

import re

from django.views.debug import SafeExceptionReporterFilter as DjangoFilter


class SafeExceptionReporterFilter(DjangoFilter):
    """
    Django's filter, plus settings whose name contains BROKER, DATABASE_URL, DSN,
    LOCATION or VALKEY_URL, and any entry named exactly "username".

    The Valkey and broker URLs carry the password, and SENTRY_DSN the project's key.
    The SMTP login of MAILERS is a secret for some providers: Postmark takes
    the server API token as both username and password (docs/email.md). The
    match is on the whole name, so settings such as AXES_USERNAME_FORM_FIELD stay
    readable. See docs/security.md#exception-reports.
    """

    hidden_settings = re.compile(
        f"{DjangoFilter.hidden_settings.pattern}|BROKER|DATABASE_URL|DSN|LOCATION|VALKEY_URL|^USERNAME$",
        flags=re.IGNORECASE,
    )
