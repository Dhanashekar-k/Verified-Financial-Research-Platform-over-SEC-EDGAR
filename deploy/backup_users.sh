#!/usr/bin/env bash
# Dump the tables that cannot be rebuilt from the lake export (tenants, api_keys, invite_codes,
# usage_log, feedback) to s3://<bucket>/backups/ (7-day lifecycle in modules/lake). Run nightly by
# edgarqa-backup.timer; run by hand before `make destroy-compute`.
set -euo pipefail
BUCKET="${1:?usage: backup_users.sh <lake-bucket>}"
STAMP=$(date -u +%Y-%m-%dT%H%M%SZ)
docker exec edgarqa-pg pg_dump -U postgres \
  -t tenants -t api_keys -t invite_codes -t usage_log -t feedback postgres \
  | gzip \
  | aws s3 cp - "s3://${BUCKET}/backups/users-${STAMP}.sql.gz" --only-show-errors
echo "backed up to s3://${BUCKET}/backups/users-${STAMP}.sql.gz"
