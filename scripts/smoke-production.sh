#!/usr/bin/env bash
# Start docker/prod/compose.yaml with throwaway values and use it as a deployment is
# used: through nginx, with a login, a task, a backup and a restore. The docker job of
# CI runs it; to run it by hand, build the image first:
#   docker build -f docker/prod/Dockerfile -t smoke-prod-django . && scripts/smoke-production.sh
# It works on a copy of docker/prod, on ports 28000, 28080 and 28443, and removes what it
# started.
set -euo pipefail

cd "$(dirname "$0")/.."
# Compose prefers the shell's values to the file's.
unset POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD DATABASE_URL VALKEY_URL
work="$(mktemp -d)"
cp -R docker/prod "$work/prod"
compose() { docker compose -f "$work/prod/compose.yaml" "$@"; }
manage() { compose exec -T django python manage.py "$@"; }
secret() { python3 -c 'import secrets; print(secrets.token_urlsafe(50))'; }

finish() {
    status=$?
    trap - EXIT
    if [ "$status" -ne 0 ]; then
        compose logs --tail 50
        docker logs smoke-nginx || true
    fi
    docker rm -f smoke-nginx > /dev/null 2>&1 || true
    compose down --volumes --timeout 5 > /dev/null 2>&1
    rm -rf "$work"
    exit "$status"
}
trap finish EXIT

mkdir -p "$work/uploads/public" "$work/backups" "$work/tls/api.smoke.invalid"
chmod 755 "$work"
chmod -R 777 "$work/uploads"
echo '<script>1</script>' > "$work/uploads/public/page.html"

# As an operator fills it in: the example, with its placeholders replaced.
sed -e 's/^PROJECT_NAME=.*/PROJECT_NAME=smoke/' \
    -e 's/^COMPOSE_PROFILES=.*/&,beat/' \
    -e "s|^DOCKER_PROD_DJANGO_UPLOADS_PATH=.*|DOCKER_PROD_DJANGO_UPLOADS_PATH=$work/uploads|" \
    -e "s/^DOCKER_PROD_DJANGO_PORT=.*/DOCKER_PROD_DJANGO_PORT=28000/" \
    -e "s/^DJANGO_SECRET_KEY=.*/DJANGO_SECRET_KEY=$(secret)/" \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(secret)/" \
    -e "s/^VALKEY_PASSWORD=.*/VALKEY_PASSWORD=$(secret)/" \
    -e 's|^DJANGO_ADMIN_URL=.*|DJANGO_ADMIN_URL=smoke-admin/|' \
    -e 's/^DJANGO_MAILER_HOST=.*/DJANGO_MAILER_HOST=smtp.smoke.invalid/' \
    -e 's/example\.com/smoke.invalid/g' \
    docker/prod/.env.example > "$work/prod/.env"
sed -i 's/^DJANGO_ALLOWED_HOSTS=.*/DJANGO_ALLOWED_HOSTS=api.smoke.invalid/' "$work/prod/.env"

echo "== The stack starts, and every service is healthy"
compose up --detach --no-build --wait 2> /dev/null
manage check --deploy --fail-level WARNING

echo "== nginx in front of it"
sed -e 's/^\( *server_name \).*/\1api.smoke.invalid;/' \
    -e 's|/etc/letsencrypt/live/[^/]*/|/etc/letsencrypt/live/api.smoke.invalid/|' \
    -e 's|\( alias \).*/uploads/|\1/srv/uploads/|' \
    -e 's/127\.0\.0\.1:8000/127.0.0.1:28000/' \
    -e 's/staff-path/smoke-admin/' \
    -e 's/^\( *listen .*\)\b80\b/\128080/' -e 's/^\( *listen .*\)\b443\b/\128443/' \
    docker/prod/nginx.conf.example > "$work/nginx.conf"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 \
    -subj /CN=api.smoke.invalid -addext subjectAltName=DNS:api.smoke.invalid \
    -keyout "$work/tls/api.smoke.invalid/privkey.pem" \
    -out "$work/tls/api.smoke.invalid/fullchain.pem" 2> /dev/null
docker run --detach --name smoke-nginx --network host \
    --volume "$work/nginx.conf:/etc/nginx/conf.d/default.conf:ro,z" \
    --volume "$work/tls:/etc/letsencrypt/live:ro,z" \
    --volume "$work/uploads:/srv/uploads:ro,z" \
    nginx:1.30.9@sha256:3365b0811db5367912f2591c660ec6b4ec3795f3a9e02f675104d1bd25bbb652 > /dev/null

# answers <status> <text in the headers or the body> <curl arguments>
answers() {
    local status="$1" text="$2" answer
    shift 2
    answer="$(curl --silent --include --retry 5 --retry-connrefused \
        --cacert "$work/tls/api.smoke.invalid/fullchain.pem" \
        --connect-to api.smoke.invalid:443:127.0.0.1:28443 \
        --connect-to api.smoke.invalid:80:127.0.0.1:28080 "$@")"
    if ! grep -qE "^HTTP/[0-9.]+ $status" <<< "$answer" || ! grep -qF -- "$text" <<< "$answer"; then
        printf 'Expected %s with %s, got:\n%s\n' "$status" "$text" "$answer" >&2
        return 1
    fi
}
site=https://api.smoke.invalid
login=(--header 'Content-Type: application/json' --data '{"email":"nobody@smoke.invalid","password":"wrong"}')
answers 401 not_authenticated "$site/api/v1/users/me/"
answers 400 email_password_mismatch "${login[@]}" "$site/_allauth/app/v1/auth/login"
compose logs --no-log-prefix django | grep -F '/_allauth/app/v1/auth/login' | grep -E '"request_id": "[0-9a-f]{32}"' > /dev/null
answers 404 nginx "$site/health/"
answers 403 nginx "$site/smoke-admin/"
answers 200 "sandbox" "$site/media/page.html"
answers 403 "HTTPS is required" http://api.smoke.invalid/api/v1/users/me/
head -c 21000000 /dev/zero > "$work/too-large"
answers 413 request_too_large --header 'Expect:' --data-binary "@$work/too-large" "$site/api/v1/users/me/"

echo "== The failed login is counted in Valkey"
# shellcheck disable=SC2016  # The container expands it.
keys="$(compose exec -T valkey sh -c 'VALKEYCLI_AUTH="$VALKEY_PASSWORD" valkey-cli --scan --pattern "*allauth:rl:*"')"
test -n "$keys"

echo "== The worker runs a task"
task="$(compose exec -T celery_worker celery --app config call core.ping | tr -d '\r')"
for _ in $(seq 1 30); do
    if compose logs celery_worker | grep -F "$task" | grep -F succeeded > /dev/null; then done=yes && break; fi
    sleep 1
done
test "${done:-}" = yes

echo "== No service is restarting"
# `up --wait` does not notice it in a service without a health check, such as beat.
compose ps --quiet | xargs docker inspect --format '{{.RestartCount}} {{.Name}}' | tee "$work/restarts"
if grep -v '^0 ' "$work/restarts"; then exit 1; fi

echo "== A backup restores (docs/deploy.md#restore)"
manage shell -c "from apps.users.models import User; User.objects.create_user(email='kept@smoke.invalid')" > /dev/null
"$work/prod/backup.sh" "$work/backups"
# shellcheck disable=SC2016  # The container expands it.
compose exec -T postgres_db sh -c 'createdb -U "$POSTGRES_USER" restored && pg_restore -U "$POSTGRES_USER" -d restored --exit-on-error' < "$work"/backups/*.dump
compose stop django celery_worker celery_beat 2> /dev/null
# shellcheck disable=SC2016  # The container expands it.
compose exec -T postgres_db sh -c 'psql -q1 -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres -c "ALTER DATABASE \"$POSTGRES_DB\" RENAME TO before_restore" -c "ALTER DATABASE restored RENAME TO \"$POSTGRES_DB\""'
compose up --detach --no-build --wait 2> /dev/null
manage shell -c "from apps.users.models import User; User.objects.get(email='kept@smoke.invalid')" > /dev/null
answers 401 not_authenticated "$site/api/v1/users/me/"

echo "== All good"
