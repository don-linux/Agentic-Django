"""The nginx sample in docs/NEXT-STEPS.md keeps the directives production needs.

The host proxy is the only client of Gunicorn (docs/deploy.md#proxy): a copy of
the sample without one of these publishes a site that loops on HTTPS, trusts a
forged client IP, exposes /health/, forwards unknown hosts to Django (each one a
DisallowedHost error report), redirects API calls from HTTP to HTTPS (ASVS
V4.1.2), lets failed credentials through uncounted, or names the nginx version
in the Server header of the port 80 redirect and of nginx's own error pages
(server_tokens off belongs in the http context). The sample also never pins the
TLS key-exchange groups: nginx's own default is the OpenSSL list, which offers
the post-quantum hybrid X25519MLKEM768 from OpenSSL 3.5 on
(docs/cookbook/post-quantum.md).
"""

from __future__ import annotations

from scripts.checks._files import read_text

RULE = "keep the production directives, and pin no TLS groups, in the nginx sample"
SAMPLE = "docs/NEXT-STEPS.md"
REQUIRED = (
    # Unknown host names never reach Django.
    "listen 80 default_server;",
    "listen 443 ssl default_server;",
    "ssl_reject_handshake on;",
    "return 444;",
    # Plain HTTP never redirects the API (ASVS 5.0 V4.1.2).
    (
        "location ~ ^/(api|_allauth)/ {\n"
        "        default_type application/json;\n"
        '        add_header X-Content-Type-Options "nosniff" always;\n'
        "        return 403"
    ),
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
# Directives of the http context, before the first server block, so that every
# server inherits them.
HTTP_CONTEXT = (
    # The version stays out of every Server header, not only the API server's.
    "server_tokens off;",
)
# Directives the sample leaves out: a pinned group list drops the hybrid group on
# an OpenSSL that has it, and stops nginx from starting on one that does not.
FORBIDDEN = ("ssl_ecdh_curve",)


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
    directives = [
        line.split(maxsplit=1)[0].rstrip(";")
        for line in sample.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    http_context = sample.partition("\nserver {")[0]
    return [
        *(
            f"{SAMPLE}: the nginx sample lacks {item!r}"
            for item in REQUIRED
            if item not in sample
        ),
        *(
            f"{SAMPLE}: the nginx sample lacks {item!r} before its first server block"
            for item in HTTP_CONTEXT
            if item not in http_context.splitlines()
        ),
        *(
            f"{SAMPLE}: the nginx sample sets {item!r}; leave the groups to OpenSSL"
            for item in FORBIDDEN
            if item in directives
        ),
    ]
