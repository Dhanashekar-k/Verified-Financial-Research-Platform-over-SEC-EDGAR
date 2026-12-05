#!/usr/bin/env bash
# Deploy one release of the API on the serving box (run as root, over SSM, by the deploy workflow
# or by hand: see docs/runbook.md).
#
#   deploy.sh <git-sha>            deploy that release; roll back to the previous one if it is unhealthy
#   deploy.sh --rollback           go back to the previous release without building anything
#
# Steps: read the secrets from SSM into a root-only env file, pull the image from ECR, stop the
# running container, start the new one, poll /v1/health for 60 s. If the health check fails the
# previous image is started again and the script exits 1 (the workflow then fails). The state is two
# files: /opt/edgarqa/current and /opt/edgarqa/previous (image tags).
set -euo pipefail

ROOT="${EDGARQA_ROOT:-/opt/edgarqa}"
SYSTEMD_DIR="${EDGARQA_SYSTEMD_DIR:-/etc/systemd/system}"
PREFIX="${EDGARQA_SSM_PREFIX:-/edgarqa}"
REPO="${EDGARQA_ECR_REPO:-edgarqa-api}"
NAME=edgarqa-api
HEALTH_URL=http://127.0.0.1:80/v1/health
HEALTH_SECONDS="${EDGARQA_HEALTH_SECONDS:-60}"

[ "$(id -u)" = 0 ] || [ -n "${EDGARQA_ROOT:-}" ] || { echo "run as root"; exit 1; }
mkdir -p "$ROOT" "$ROOT/data"

TOKEN=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
REGION=$(curl -fsS -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/placement/region)
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
BUCKET="${EDGARQA_LAKE_BUCKET:-edgarqa-lake-${ACCOUNT}}"

param() { aws ssm get-parameter --with-decryption --name "${PREFIX}/$1" --query Parameter.Value --output text; }

write_env() {
  local anthropic
  anthropic=$(param anthropic_api_key)
  [ "$anthropic" != "REPLACE_ME" ] || { echo "the Anthropic key is still the placeholder: aws ssm put-parameter --name ${PREFIX}/anthropic_api_key --type SecureString --overwrite --value ..."; exit 1; }
  [ -s "$ROOT/pgpass" ] || { echo "$ROOT/pgpass missing: run serving/box/setup_postgres.sh first"; exit 1; }
  (
    umask 077
    {
      echo "EDGARQA_ANTHROPIC_API_KEY=$anthropic"
      echo "EDGARQA_LLM_MODE=live"
      echo "EDGARQA_API_PEPPER=$(param api_pepper)"
      echo "EDGARQA_API_ORIGIN_VERIFY=$(param origin_verify)"
      echo "EDGARQA_API_ADMIN_TOKEN=$(param admin_token)"
      echo "EDGARQA_API_CORS_ORIGIN=$(param cors_origin)"
      echo "EDGARQA_API_DSN=postgresql://postgres:$(cat "$ROOT/pgpass")@127.0.0.1:5432/postgres"
      echo "EDGARQA_API_OTLP_ENDPOINT=http://127.0.0.1:4318"
      echo "EDGARQA_API_POOL_MAX=20"
      echo "EDGARQA_API_ENGINE_POOL=3"
      echo "EDGARQA_API_VERIFIER=off"
      # Tuning without a redeploy: one KEY=value per line (rate limits, spend cap, ...).
      if [ -f "$ROOT/api.override.env" ]; then cat "$ROOT/api.override.env"; fi
    } > "$ROOT/api.env.new"
  )
  mv "$ROOT/api.env.new" "$ROOT/api.env"
}

start_container() {  # $1 = image tag
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  # Host networking: Postgres listens on the box's 127.0.0.1 and Jaeger's OTLP port is published
  # there too. The container has no AWS credentials (IMDS hop limit 1), a read-only root
  # filesystem, no capability but the one that lets it bind port 80, and cannot gain privileges.
  docker run -d --name "$NAME" --restart unless-stopped --network host \
    --env-file "$ROOT/api.env" \
    --read-only --tmpfs /tmp \
    --cap-drop ALL --cap-add NET_BIND_SERVICE --security-opt no-new-privileges:true \
    -v "$ROOT/data:/app/data:ro" \
    -e EDGARQA_EMBED_MODEL_DIR=/app/data/models/bge-small-en-v1.5 \
    --log-driver json-file --log-opt max-size=20m --log-opt max-file=3 \
    "${REGISTRY}/${REPO}:$1" >/dev/null
}

healthy() {
  for _ in $(seq 1 $((HEALTH_SECONDS / 2))); do
    if curl -fsS --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  return 1
}

ensure_jaeger() {
  docker inspect edgarqa-jaeger >/dev/null 2>&1 && { docker start edgarqa-jaeger >/dev/null 2>&1 || true; return; }
  # Bound to 127.0.0.1: read it through an SSM port-forward, never the internet.
  docker run -d --name edgarqa-jaeger --restart unless-stopped \
    -e MEMORY_MAX_TRACES=5000 \
    -p 127.0.0.1:16686:16686 -p 127.0.0.1:4318:4318 -p 127.0.0.1:4317:4317 \
    jaegertracing/all-in-one:1.62.0 >/dev/null
}

install_timers() {  # the nightly backup of the tables the export cannot rebuild
  install -m 755 "$HERE/backup_users.sh" "$ROOT/backup_users.sh"
  sed "s#__BUCKET__#${BUCKET}#" "$HERE/edgarqa-backup.service" > "$SYSTEMD_DIR/edgarqa-backup.service"
  install -m 644 "$HERE/edgarqa-backup.timer" "$SYSTEMD_DIR/edgarqa-backup.timer"
  systemctl daemon-reload
  systemctl enable --now edgarqa-backup.timer >/dev/null
}

prune_images() {  # keep the live and the previous image (the rollback target); drop the rest
  local keep1="$1" keep2="${2:-}" tag
  for tag in $(docker images "${REGISTRY}/${REPO}" --format '{{.Tag}}'); do
    if [ "$tag" != "$keep1" ] && [ "$tag" != "$keep2" ]; then
      docker rmi "${REGISTRY}/${REPO}:${tag}" >/dev/null 2>&1 || true
    fi
  done
}

HERE="$(cd "$(dirname "$0")" && pwd)"

if [ "${1:-}" = "--rollback" ]; then
  [ -s "$ROOT/previous" ] || { echo "no previous release recorded"; exit 1; }
  TARGET=$(cat "$ROOT/previous")
  aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
  docker pull "${REGISTRY}/${REPO}:${TARGET}" >/dev/null
  write_env; start_container "$TARGET"
  healthy || { echo "rollback target $TARGET is not healthy"; docker logs --tail 40 "$NAME" || true; exit 1; }
  OLD=$(cat "$ROOT/current" 2>/dev/null || true)
  echo "$TARGET" > "$ROOT/current"
  [ -z "$OLD" ] || echo "$OLD" > "$ROOT/previous"
  echo "rolled back to $TARGET"; exit 0
fi

SHA="${1:?usage: deploy.sh <git-sha> | --rollback}"
PREVIOUS=$(cat "$ROOT/current" 2>/dev/null || true)

write_env
ensure_jaeger
install_timers

# Models: staged once from the lake bucket (make stage-model); sync is a no-op when unchanged.
aws s3 sync "s3://${BUCKET}/artifacts/models/" "$ROOT/data/models/" --only-show-errors || echo "warning: model sync failed; using what is on disk"

aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
docker pull "${REGISTRY}/${REPO}:${SHA}" >/dev/null

start_container "$SHA"
if healthy; then
  # Re-deploying the release that is already live must not make it its own rollback target.
  if [ -n "$PREVIOUS" ] && [ "$PREVIOUS" != "$SHA" ]; then echo "$PREVIOUS" > "$ROOT/previous"; fi
  echo "$SHA" > "$ROOT/current"
  prune_images "$SHA" "$PREVIOUS"
  echo "deployed $SHA (previous: ${PREVIOUS:-none})"
  exit 0
fi

echo "release $SHA failed its health check; last log lines:"
docker logs --tail 40 "$NAME" 2>&1 || true
if [ -n "$PREVIOUS" ]; then
  echo "rolling back to $PREVIOUS"
  start_container "$PREVIOUS"
  if healthy; then echo "rolled back to $PREVIOUS"; else echo "ROLLBACK ALSO UNHEALTHY: see docs/runbook.md"; fi
else
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  echo "no previous release to roll back to"
fi
exit 1
