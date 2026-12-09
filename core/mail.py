"""An SMTP backend that checks the server's certificate."""

from __future__ import annotations

import ssl
from functools import cached_property
from typing import override

from django.core.mail.backends.smtp import EmailBackend


class VerifiedSMTPEmailBackend(EmailBackend):
    """
    Django's SMTP backend, with certificate and host name checks on TLS.

    Django passes no TLS context unless a client certificate is configured, and
    smtplib then builds one that verifies nothing (`ssl._create_stdlib_context`
    sets CERT_NONE): STARTTLS and implicit TLS encrypt, but anyone on the path
    to the provider can impersonate it and read the verification codes and the
    SMTP password. `ssl.create_default_context()` verifies the certificate
    against the system CAs and the host name. See docs/email.md#how-it-works.
    """

    @cached_property
    @override
    def ssl_context(self) -> ssl.SSLContext:
        context = ssl.create_default_context()
        if self.ssl_certfile:
            context.load_cert_chain(self.ssl_certfile, self.ssl_keyfile)
        return context
