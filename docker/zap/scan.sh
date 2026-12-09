#!/usr/bin/env bash
# A ZAP scan of the production stack, as docs/deploy.md runs it: the prod compose
# file behind the nginx of docs/NEXT-STEPS.md#nginx, on a throwaway Compose project
# with generated secrets. See docs/zap.md.
#
#   docker/zap/scan.sh [report-folder]     (needs docker, uv, python3 and openssl)
#
# Exit status: 0 when every alert is one of the documented ones in .zap/rules.tsv,
# 1 when a scan found an alert that file does not accept, or one could not run.
set -euo pipefail

cd "$(dirname "$0")/../.."
REPORTS="$(realpath -m "${1:-zap-reports}")"
mkdir -p "$REPORTS"

export PROJECT_NAME=zap
export ZAP_WORK
ZAP_WORK="$(mktemp -d)"
chmod 777 "$ZAP_WORK"
UPLOADS="$ZAP_WORK/uploads"
mkdir -p "$UPLOADS/public" "$ZAP_WORK/certs"
export COMPOSE_FILE=docker/prod/compose.yaml:docker/zap/compose.yaml
HOST=api.zap.test
status=0

compose() {
  # The shell's own POSTGRES_*, VALKEY_URL and DJANGO_* (the tests export them)
  # must not win over docker/prod/.env.
  env -u POSTGRES_DB -u POSTGRES_USER -u POSTGRES_PASSWORD -u POSTGRES_HOST \
    -u POSTGRES_PORT -u VALKEY_URL -u DJANGO_SETTINGS_MODULE docker compose "$@"
}

cleanup() {
  compose logs --no-color django nginx >"$REPORTS/stack.log" 2>&1 || true
  compose --profile scan down --volumes --remove-orphans >/dev/null 2>&1 || true
  rm -f docker/prod/.env
  rm -rf "$ZAP_WORK"
}
trap cleanup EXIT

if [ -e docker/prod/.env ]; then
  echo "docker/prod/.env exists: this script would overwrite and delete it" >&2
  exit 2
fi

# docker/prod/.env from the example, every secret generated for this run and never
# printed; .test names are allowed only for tests, which is what this is.
python3 - "$UPLOADS" <<'PY'
import os
import secrets
import sys
from pathlib import Path

values = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
    "DJANGO_ADMIN_URL": f"admin-{secrets.token_hex(8)}/",
    "DJANGO_ALLOWED_HOSTS": "api.zap.test",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "https://app.zap.test",
    "FRONTEND_URL": "https://app.zap.test",
    "CORS_ALLOWED_ORIGINS": "https://app.zap.test",
    "DJANGO_DEFAULT_FROM_EMAIL": "ZAP <noreply@zap.test>",
    "POSTGRES_PASSWORD": secrets.token_hex(24),
    "VALKEY_PASSWORD": secrets.token_hex(24),
    "DJANGO_MAILER_HOST": "mailpit",
    "DJANGO_MAILER_PORT": "1025",
    "DJANGO_MAILER_USE_TLS": "False",
    "DOCKER_PROD_DJANGO_UPLOADS_PATH": sys.argv[1],
    "DOCKER_PROD_USER_UID": str(os.getuid()),
    "DOCKER_PROD_USER_GID": str(os.getgid()),
}
lines = []
for line in Path("docker/prod/.env.example").read_text().splitlines():
    name = line.split("=", 1)[0]
    if "=" in line and not line.startswith("#") and name in values:
        line = f'{name}="{values.pop(name)}"'
    lines.append(line)
lines += [f'{name}="{value}"' for name, value in values.items()]
Path("docker/prod/.env").write_text("\n".join(lines) + "\n")

# nginx: the sample of docs/NEXT-STEPS.md, with this host, the django service and
# the generated certificate.
text = Path("docs/NEXT-STEPS.md").read_text()
sample = text.partition("\n## Nginx\n")[2].partition("```nginx\n")[2].partition("```")[0]
sample = sample.replace("example.com", "api.zap.test")
sample = sample.replace("http://127.0.0.1:8000", "http://django:8000")
sample = sample.replace("/etc/letsencrypt/live/api.zap.test/", "/etc/nginx/certs/")
Path(os.environ["ZAP_WORK"], "nginx.conf").write_text(sample)
PY
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=$HOST" \
  -addext "subjectAltName=DNS:$HOST" \
  -keyout "$ZAP_WORK/certs/privkey.pem" -out "$ZAP_WORK/certs/fullchain.pem" 2>/dev/null
chmod 644 "$ZAP_WORK"/certs/*

# The image is built here, as `compose up` would: the stack is the one to ship.
compose up --detach --build --wait --wait-timeout 600
compose --profile scan pull zap >/dev/null 2>&1 || true

# A throwaway user (through the emailed code, like a client), a staff user for the
# admin and Swagger, and the allauth spec, which the template does not serve.
compose exec -T django python - <<'PY' >"$ZAP_WORK/accounts.env"
import json
import re
import secrets
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import http.cookiejar

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model

ctx = ssl._create_unverified_context()
API = "https://api.zap.test"
HOST = {"Host": "api.zap.test"}


def call(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json", **HOST}
    if token:
        headers["X-Session-Token"] = token
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(API + path, data, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15, context=ctx) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def mailpit(path):
    with urllib.request.urlopen("http://mailpit:8025/api/v1" + path, timeout=15) as r:
        return json.loads(r.read())


def new_user(prefix):
    email = f"{prefix}-{secrets.token_hex(3)}@zap.test"
    password = secrets.token_urlsafe(18)
    status, body = call("POST", "/_allauth/app/v1/auth/signup", {"email": email, "password": password})
    assert status == 401, (status, body)
    pending = json.loads(body)["meta"]["session_token"]
    query = urllib.parse.quote(f"to:{email}")
    for _ in range(30):
        found = mailpit(f"/search?query={query}")["messages"]
        if found:
            break
        time.sleep(1)
    text = mailpit(f"/message/{found[0]['ID']}")["Text"]
    code = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)\s*$", text).group(1)
    status, body = call("POST", "/_allauth/app/v1/auth/email/verify", {"key": code}, pending)
    assert status == 200, (status, body)
    status, body = call("POST", "/_allauth/app/v1/auth/login", {"email": email, "password": password})
    assert status == 200, (status, body)
    token = json.loads(body)["meta"]["session_token"]
    status, body = call("GET", "/api/v1/users/me/", token=token)
    assert status == 200, (status, body)
    return token, json.loads(body)["id"]


api_token, user_id = new_user("zap-api")
auth_token, _ = new_user("zap-auth")

User = get_user_model()
staff_email, staff_password = "zap-staff@zap.test", secrets.token_urlsafe(18)
User.objects.create_superuser(email=staff_email, password=staff_password)
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor(jar)
)
login = f"{API}/{settings.ADMIN_URL}login/"
html = opener.open(urllib.request.Request(login, headers=HOST)).read().decode()
csrf = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
data = urllib.parse.urlencode(
    {
        "csrfmiddlewaretoken": csrf,
        "username": staff_email,
        "password": staff_password,
        "next": f"/{settings.ADMIN_URL}",
    }
).encode()
opener.open(urllib.request.Request(login, data, {"Referer": login, **HOST}))
cookie = "; ".join(f"{c.name}={c.value}" for c in jar)
assert "sessionid" in cookie
print(f"API_TOKEN={api_token}")
print(f"AUTH_TOKEN={auth_token}")
print(f"USER_ID={user_id}")
print(f"ADMIN_URL={settings.ADMIN_URL}")
print(f"STAFF_COOKIE='{cookie}'")
PY
set -a
# shellcheck disable=SC1091
. "$ZAP_WORK/accounts.env"
set +a

# allauth serves its OpenAPI spec only when told to: this reads it from the code,
# minus the operations that would end the scan's own session or change its account.
cp docs/openapi.json "$ZAP_WORK/ninja.json"
DJANGO_SETTINGS_MODULE=config.settings.test POSTGRES_DB=x POSTGRES_USER=x POSTGRES_PASSWORD=x \
  uv run --locked --with pyyaml python - "$ZAP_WORK/allauth.json" <<'PY'
import json
import sys

import config.settings.test as settings

settings.HEADLESS_SERVE_SPECIFICATION = True

import django

django.setup()

from allauth.headless.spec.internal.schema import get_schema

spec = get_schema()
for method, path in (
    ("delete", "/_allauth/app/v1/auth/session"),
    ("post", "/_allauth/app/v1/account/password/change"),
    ("post", "/_allauth/app/v1/tokens/refresh"),
    ("delete", "/_allauth/app/v1/account/email"),
):
    spec["paths"].get(path, {}).pop(method, None)
json.dump(spec, open(sys.argv[1], "w"))
PY
cp .zap/rules.tsv "$ZAP_WORK/rules.tsv"

zap() {
  # name, then the packaged script and its arguments. A warning or failure the
  # rules file does not accept is exit 1 or 2; -I is not used on purpose.
  local name="$1" script="$2"
  shift 2
  local code=0
  compose --profile scan run --rm -T "${ZAP_ENV[@]}" zap "$script" -c rules.tsv \
    -r "$name.html" -J "$name.json" "$@" >"$REPORTS/$name.txt" 2>&1 || code=$?
  cp "$ZAP_WORK/$name.html" "$ZAP_WORK/$name.json" "$REPORTS/" 2>/dev/null || true
  echo "$name: exit $code"
  if [ "$code" -ne 0 ]; then
    grep -E '^(WARN|FAIL)' "$REPORTS/$name.txt" || true
    status=1
  fi
}
# One thread and a pause: allauth rate-limits, and a flood would only measure that.
SLOW="-config scanner.threadPerHost=1 -config scanner.delayInMs=120"

ZAP_ENV=()
zap baseline-site zap-baseline.py -t "https://$HOST/" -a -j -m 2
zap baseline-admin zap-baseline.py -t "https://$HOST/$ADMIN_URL" -a -j -m 2
ZAP_ENV=(-e ZAP_AUTH_HEADER=Cookie -e "ZAP_AUTH_HEADER_VALUE=$STAFF_COOKIE" -e "ZAP_AUTH_HEADER_SITE=$HOST")
zap baseline-swagger zap-baseline.py -t "https://$HOST/api/v1/docs/" -a -j -m 2
ZAP_ENV=(-e ZAP_AUTH_HEADER=X-Session-Token -e "ZAP_AUTH_HEADER_VALUE=$API_TOKEN" -e "ZAP_AUTH_HEADER_SITE=$HOST")
zap api-ninja zap-api-scan.py -t /zap/wrk/ninja.json -f openapi -O "https://$HOST" -a \
  -z "$SLOW -config formhandler.fields.field(0).fieldId=id -config formhandler.fields.field(0).value=$USER_ID -config formhandler.fields.field(0).enabled=true"
ZAP_ENV=()
zap api-allauth-anonymous zap-api-scan.py -t /zap/wrk/allauth.json -f openapi -O "https://$HOST" -a -z "$SLOW"
ZAP_ENV=(-e ZAP_AUTH_HEADER=X-Session-Token -e "ZAP_AUTH_HEADER_VALUE=$AUTH_TOKEN" -e "ZAP_AUTH_HEADER_SITE=$HOST")
zap api-allauth-authenticated zap-api-scan.py -t /zap/wrk/allauth.json -f openapi -O "https://$HOST" -a -z "$SLOW"

exit "$status"
