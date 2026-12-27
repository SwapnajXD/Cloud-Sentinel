#!/usr/bin/env bash
# Restore into a fresh scratch database and verify schema. Never modify the live database.
set -euo pipefail
if [[ $# -ne 1 || ! -f $1 ]]; then
  printf 'Usage: %s backup.dump\n' "$0" >&2
  exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
compose=(docker compose --env-file "${SENTINEL_COMPOSE_ENV_FILE:-$root/infra/.env}" -f "$root/infra/docker-compose.yml")
scratch="sentinel_restore_$(date +%s)_${RANDOM}"
"${compose[@]}" exec -T db createdb -U postgres "$scratch"
trap '"${compose[@]}" exec -T db dropdb -U postgres --if-exists "$scratch"' EXIT
"${compose[@]}" exec -T db pg_restore -U postgres --exit-on-error --no-owner -d "$scratch" < "$1"
"${compose[@]}" exec -T db psql -U postgres -d "$scratch" -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS migrations FROM schema_migrations;' -c 'SELECT count(*) AS reports FROM audit_reports;'
printf 'Backup restored and verified in scratch database.\n'
