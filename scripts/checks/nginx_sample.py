"""The nginx sample in docs/NEXT-STEPS.md keeps the directives production needs.

The host proxy is the only client of Gunicorn (docs/deploy.md#proxy): a copy of
the sample without one of these publishes a site that loops on HTTPS, trusts a
forged client IP, exposes /health/, forwards unknown hosts to Django (each one a
DisallowedHost error report) or lets failed credentials through uncounted.
"""

from __future__ import annotations

from scripts.checks._files import read_text

RULE = "keep the production directives in the nginx sample of docs/NEXT-STEPS.md"
SAMPLE = "docs/NEXT-STEPS.md"
REQUIRED = (
    # Unknown host names never reach Django.
    "listen 80 default_server;",
    "listen 443 ssl default_server;",
    "ssl_reject_handshake on;",
    "return 444;",
    # Requests whose credentials fail are counted before Django.
    "limit_req_zone $binary_remote_addr zone=api_per_ip",
    "location /api/ {\n        limit_req zone=api_per_ip",
    "location / {\n        limit_req zone=api_per_ip",
    "limit_req_status 429;",
    # Django's view of the request.
    "proxy_set_header X-Forwarded-Proto https;",
    "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
    # The probes stay local.
    "location ^~ /health/ {\n        allow 127.0.0.1;\n        deny all;",
)


def _sample(text: str) -> str | None:
    _, found, rest = text.partition("\n## Nginx\n")
    if not found:
        return None
    _, found, rest = rest.partition("```nginx\n")
    return rest.partition("```")[0] if found else None


def problems() -> list[str]:
    text = read_text(SAMPLE)
    sample = None if text is None else _sample(text)
    if sample is None:
        return [f"{SAMPLE}: no nginx block under ## Nginx"]
    return [
        f"{SAMPLE}: the nginx sample lacks {item!r}"
        for item in REQUIRED
        if item not in sample
    ]
