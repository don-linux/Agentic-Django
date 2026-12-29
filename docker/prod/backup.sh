#!/bin/sh
# Dump the bundled PostgreSQL into a folder of the host, and delete the dumps older
# than 30 days: backup.sh <folder>. See docs/deploy.md#backups.
set -eu

folder="${1:?usage: backup.sh <folder>}"
file="$folder/$(date +%F-%H%M%S).dump"
umask 077

# Session keys are sign-ins, so their rows stay out. The dump gets its name once it
# is complete; a partial one would fill the disk.
trap 'rm -f "$file.tmp"' EXIT
docker compose -f "$(dirname "$0")/compose.yaml" exec -T postgres_db sh -c '
    pg_dump --username "$POSTGRES_USER" --format custom \
        --exclude-table-data=django_session \
        --exclude-table-data=usersessions_usersession \
        "$POSTGRES_DB"' > "$file.tmp"
mv "$file.tmp" "$file"
find "$folder" -name '*.dump' -mtime +29 -delete
