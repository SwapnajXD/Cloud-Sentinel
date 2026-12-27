#!/usr/bin/env bash
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
backup_dir=${1:-"$root/backups"}
mkdir -p -- "$backup_dir"
backup=$(mktemp "$backup_dir/cloud-sentinel-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX.dump")
trap 'rm -f -- "$backup"' EXIT
compose=(docker compose --env-file "${SENTINEL_COMPOSE_ENV_FILE:-$root/infra/.env}" -f "$root/infra/docker-compose.yml")
"${compose[@]}" exec -T db pg_dump -U postgres -d cloud_sentinel -Fc > "$backup"
# Check archive readability before retaining it.
"${compose[@]}" exec -T db pg_restore --list < "$backup" > /dev/null
trap - EXIT
printf 'Backup created: %s\n' "$backup"
