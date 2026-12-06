#!/usr/bin/env bash
# Build the ingestion Lambda image (linux/arm64, M10) and optionally push it to ECR.
#
#   scripts/ingest_image.sh            build locally, print the tag (no cloud write)
#   YES=1 scripts/ingest_image.sh      also log in to ECR and push (a cloud write: you run it)
#
# The tag is the git commit (the repository's tags are immutable). Pushing a dirty tree is
# refused unless ALLOW_DIRTY=1, because the tag would not describe the image. Afterwards set
# `ingest_image_tag` to the printed tag in envs/dev and apply (docs/plan/M10_incremental_ingestion.md).
set -euo pipefail
cd "$(dirname "$0")/.."
PROFILE="${AWS_PROFILE:-edgarqa}"; REGION="${AWS_REGION:-us-east-2}"  # PROFILE only seeds the export below
sha="$(git rev-parse --short=12 HEAD)"; dirty=""
[ -n "$(git status --porcelain --untracked-files=no)" ] && dirty="-dirty"
tag="${sha}${dirty}"
if [ -n "$dirty" ] && [ "${YES:-}" = "1" ] && [ "${ALLOW_DIRTY:-}" != "1" ]; then
  echo "refusing to push a dirty tree (tag ${tag} would not match any commit); commit first or ALLOW_DIRTY=1" >&2
  exit 1
fi

# 1. the staging directory (the Docker build context)
ctx="dist/ingest-image"
rm -rf "$ctx" && mkdir -p "$ctx/pipelines"
cp infra/ingest/Dockerfile infra/ingest/requirements-ingest.txt "$ctx/"
for pkg in common fetch parsing ingest; do
  rsync -a --exclude='__pycache__' --exclude='*.pyc' "pipelines/$pkg" "$ctx/pipelines/"
done
cp pipelines/__init__.py "$ctx/pipelines/"

# 2. the model, from the pinned Hugging Face revision; the script refuses any other sha256
uv run python -m scripts.stage_model download --dest "$ctx/model"
rm -rf "$ctx/model/.cache"

# 3. build (arm64: the functions are arm64; on an x86 host this needs qemu/buildx emulation)
local_tag="edgarqa-ingest:${tag}"
# (no provenance/SBOM attestations: they turn the image into an index, which Lambda rejects)
docker build --platform linux/arm64 --provenance=false --sbom=false -t "$local_tag" "$ctx"
echo "built ${local_tag} ($(docker image inspect "$local_tag" --format '{{.Size}}') bytes)"

if [ "${YES:-}" != "1" ]; then
  echo "dry run (nothing pushed); add YES=1 to push, then set ingest_image_tag = \"${tag}\""
  exit 0
fi
# The org SCP denies ecr:GetAuthorizationToken on the `--profile` path (found in Sprint C part 2a),
# but the same role works with exported credentials: export them once, drop the profile, and call
# `aws` plainly from here on (the same recipe as terraform and boto3, CLAUDE.md "Auth").
eval "$(aws configure export-credentials --profile "$PROFILE" --format env)"
unset AWS_PROFILE; export AWS_REGION="$REGION"
account="$(aws sts get-caller-identity --query Account --output text)"
repo="${account}.dkr.ecr.${REGION}.amazonaws.com/edgarqa-ingest"
aws ecr get-login-password | docker login --username AWS --password-stdin "${account}.dkr.ecr.${REGION}.amazonaws.com"
docker tag "$local_tag" "${repo}:${tag}"
docker push "${repo}:${tag}"
echo "pushed ${repo}:${tag}; set ingest_image_tag = \"${tag}\""
