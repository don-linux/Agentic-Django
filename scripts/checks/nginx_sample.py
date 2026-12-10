"""The nginx sample in docs/NEXT-STEPS.md keeps the directives production needs.

The host proxy is the only client of Gunicorn (docs/deploy.md#proxy): a copy of
the sample without one of these publishes a site that loops on HTTPS, trusts a
forged client IP or request id, exposes /health/, forwards unknown hosts to
Django (each one a DisallowedHost error report), redirects API calls from HTTP
to HTTPS (ASVS V4.1.2), lets failed credentials through uncounted, or names the
nginx version
in the Server header of the port 80 redirect and of nginx's own error pages
(server_tokens off in every server block), or accepts TLS 1.2 ciphers without
forward secrecy and session tickets (Mozilla's intermediate configuration).
Directives that Debian's or Ubuntu's nginx.conf already sets in the http context
stay out of it: a duplicate stops nginx from starting. The sample also never pins
the TLS key-exchange groups: nginx's own default is the OpenSSL list, which offers
the post-quantum hybrid X25519MLKEM768 from OpenSSL 3.5 on
(docs/cookbook/post-quantum.md).
"""

from __future__ import annotations

from scripts.checks import BASE_DIR

RULE = "keep the production directives, and pin no TLS groups, in the nginx sample"
# Mozilla's intermediate TLS 1.2 ciphers (guidelines 6.0): ECDHE and AEAD only.
INTERMEDIATE_CIPHERS = (
    "ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:"
    "ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:"
    "ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305"
)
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
    # nginx's own id replaces the one a client sends: Django keeps a valid one.
    "proxy_set_header X-Request-ID $request_id;",
    # The probes stay local.
    "location ^~ /health/ {\n        allow 127.0.0.1;\n        deny all;",
    # TLS 1.2 only with forward-secret AEAD ciphers; TLS 1.0 and 1.1 never.
    "ssl_protocols TLSv1.2 TLSv1.3;",
    f"ssl_ciphers {INTERMEDIATE_CIPHERS};",
    "ssl_prefer_server_ciphers off;",
)
# Directives of the http context, before the first server block. A client resumes
# a TLS session before nginx picks a server by name, so the cache is shared there.
HTTP_CONTEXT = (
    "ssl_session_cache shared:MozSSL:10m;",
    "ssl_session_timeout 1d;",
    # One ticket key per nginx start, or the rotation of CVE-2026-97629.
    "ssl_session_tickets off;",
)
# Directives the http context of Debian's or Ubuntu's nginx.conf already sets; the
# sample is included there, and a second one stops nginx ("is duplicate").
DISTRIBUTION_HTTP_CONTEXT = (
    "server_tokens",
    "ssl_protocols",
    "ssl_prefer_server_ciphers",
)
# In every server block: the version stays out of every Server header.
EVERY_SERVER = "server_tokens off;"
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
    path = BASE_DIR / SAMPLE
    sample = _sample(path.read_text(encoding="utf-8")) if path.is_file() else None
    if sample is None:
        return [f"{SAMPLE}: no nginx block under ## Nginx"]
    directives = _directives(sample)
    http_context, *servers = sample.split("\nserver {")
    http_directives = _directives(http_context)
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
        *(
            f"{SAMPLE}: the nginx sample sets {item!r} before its first server "
            "block, where Debian's nginx.conf already sets it"
            for item in DISTRIBUTION_HTTP_CONTEXT
            if item in http_directives
        ),
        *(
            f"{SAMPLE}: server block {index} of the nginx sample lacks {EVERY_SERVER!r}"
            for index, server in enumerate(servers, start=1)
            if EVERY_SERVER not in _lines(_block(server))
        ),
    ]


def _directives(text: str) -> list[str]:
    return [
        line.split(maxsplit=1)[0].rstrip(";")
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines()]


def _block(text: str) -> str:
    """The server block that `text` starts with, up to its closing brace."""
    return text.partition("\n}\n")[0]
