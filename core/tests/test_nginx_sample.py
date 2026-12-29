"""docker/prod/nginx.conf.example, for what scripts/smoke-production.sh cannot see."""

from __future__ import annotations

import re

from django.conf import settings

SAMPLE = settings.BASE_DIR / "docker/prod/nginx.conf.example"


def test_every_tls_server_sets_the_same_protocols() -> None:
    # The nginx of Debian 13 and Ubuntu 24.04 follows the default server alone; the one
    # of the smoke test, each server.
    servers = re.split(r"^server \{", SAMPLE.read_text(), flags=re.MULTILINE)[1:]
    protocols = [
        re.findall(r"^ +ssl_protocols (.+);", server, flags=re.MULTILINE)
        for server in servers
        if "listen 443 ssl" in server
    ]

    assert protocols == [["TLSv1.2 TLSv1.3"], ["TLSv1.2 TLSv1.3"]]
