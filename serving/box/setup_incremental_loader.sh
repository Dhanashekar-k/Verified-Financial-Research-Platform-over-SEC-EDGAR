#!/usr/bin/env bash
# Install and start the incremental loader on the serving box (as root, via scripts/ssm_run.sh).
#
#   setup_incremental_loader.sh <lake-bucket> <serving-loads-queue-url>
#
# Needs the code bundle (pull_bundle.sh), the Python environment (setup_python.sh) and the
# database (setup_postgres.sh) to be in place. The box role must be allowed to read the queue and
# the deltas: that is the `incremental-loader` policy the ingest Terraform module attaches.
# Idempotent: rerun after each new bundle to restart the service on the new code.
set -euo pipefail
BUCKET="${1:?usage: setup_incremental_loader.sh <lake-bucket> <serving-loads-queue-url>}"
QUEUE="${2:?usage: setup_incremental_loader.sh <lake-bucket> <serving-loads-queue-url>}"
CODE=/opt/edgarqa/code
[ -f /opt/edgarqa/env.sh ] || { echo "env.sh missing: run setup_postgres.sh first"; exit 1; }
[ -x /opt/edgarqa/venv/bin/python ] || { echo "venv missing: run setup_python.sh first"; exit 1; }
[ -f "$CODE/serving/box/edgarqa-incremental-loader.service" ] || { echo "bundle lacks the unit: run pull_bundle.sh"; exit 1; }
(umask 077; printf 'EDGARQA_LAKE_BUCKET=%s\nEDGARQA_SERVING_LOADS_QUEUE_URL=%s\n' "$BUCKET" "$QUEUE" > /opt/edgarqa/ingest.env)
install -m 644 "$CODE/serving/box/edgarqa-incremental-loader.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable edgarqa-incremental-loader.service >/dev/null
systemctl restart edgarqa-incremental-loader.service
sleep 5
systemctl is-active edgarqa-incremental-loader.service
journalctl -u edgarqa-incremental-loader.service -n 15 --no-pager
