#!/usr/bin/env bash
# Read-only cloud inventory for P1-B00.3. THE OWNER RUNS THIS; the batch that wrote it did not.
#
#   aws login --profile edgarqa
#   bash planning/v2/tools/cloud_inventory.sh            # writes planning/v2/inventory_out/<UTC stamp>/
#
# Every AWS call goes through ro(), which refuses anything that is not a describe-, list-, get- or
# `s3 ls` call, so a typo in this file cannot create, change or delete a resource. Each call's
# output goes to its own file; a call that fails (an SCP denial, a missing service) is recorded in
# errors.txt and the script carries on. Nothing is printed to the repo's tracked files.
#
# Regions: us-east-2 is the project's region; Cost Explorer, Budgets and Free Tier APIs live in
# us-east-1 (see the memory note and docs/runbook.md).
set -u
set -o pipefail

PROFILE="${AWS_PROFILE_NAME:-edgarqa}"
REGION="${INVENTORY_REGION:-us-east-2}"
GLOBAL_REGION="us-east-1"
STAMP="$(date -u +%Y-%m-%dT%H-%M-%SZ)"
OUT="${1:-planning/v2/inventory_out/$STAMP}"
mkdir -p "$OUT"
ERR="$OUT/errors.txt"
: >"$ERR"

# --- the guard: only read-only verbs get through ---------------------------------------------
ro() {
  # usage: ro <outfile> <service> <operation> [args...]   (operation is e.g. describe-instances)
  local outfile="$1" service="$2" op="$3"
  shift 3
  case "$service:$op" in
    s3:ls | s3api:list-buckets) ;;
    *:describe-* | *:list-* | *:get-*) ;;
    *)
      echo "REFUSED non-read-only call: aws $service $op" | tee -a "$ERR" >&2
      return 1
      ;;
  esac
  if ! aws --profile "$PROFILE" "$service" "$op" "$@" >"$OUT/$outfile" 2>>"$ERR.tmp"; then
    {
      echo "--- FAILED: aws $service $op $* (see $outfile)"
      cat "$ERR.tmp"
    } >>"$ERR"
  fi
  rm -f "$ERR.tmp"
}

dates() { python3 - "$1" <<'PY'
import sys, datetime as d
days = int(sys.argv[1])
end = d.date.today() + d.timedelta(days=1)
print((end - d.timedelta(days=days)).isoformat(), end.isoformat())
PY
}

echo "inventory started $STAMP profile=$PROFILE region=$REGION out=$OUT"

# --- who am I ---------------------------------------------------------------------------------
ro 00_identity.json sts get-caller-identity --region "$REGION"
ACCT="$(python3 -c "import json;print(json.load(open('$OUT/00_identity.json')).get('Account',''))" 2>/dev/null || true)"
echo "account: ${ACCT:-unknown}"

# --- plan type, end date, credits (Free Tier APIs; us-east-1 only) -----------------------------
ro 01_plan_state.json freetier get-account-plan-state --region "$GLOBAL_REGION"
ro 01_free_tier_usage.json freetier get-free-tier-usage --region "$GLOBAL_REGION" --max-results 100

# --- cost by service, last 60 days (Cost Explorer; us-east-1) ----------------------------------
read -r START END < <(dates 60)
ro 02_cost_by_service_60d.json ce get-cost-and-usage --region "$GLOBAL_REGION" \
  --time-period "Start=$START,End=$END" --granularity MONTHLY \
  --metrics UnblendedCost UsageQuantity \
  --group-by Type=DIMENSION,Key=SERVICE
# credits zero the dollar field in this account; the same period excluding credits:
ro 02_cost_by_service_60d_no_credit.json ce get-cost-and-usage --region "$GLOBAL_REGION" \
  --time-period "Start=$START,End=$END" --granularity MONTHLY \
  --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --filter '{"Not":{"Dimensions":{"Key":"RECORD_TYPE","Values":["Credit","Refund"]}}}'

# --- EC2 ---------------------------------------------------------------------------------------
ro 10_ec2_instances.json ec2 describe-instances --region "$REGION"
ro 11_ec2_volumes.json ec2 describe-volumes --region "$REGION"
ro 12_ec2_addresses.json ec2 describe-addresses --region "$REGION"
if [ -n "$ACCT" ]; then
  ro 13_ec2_snapshots.json ec2 describe-snapshots --region "$REGION" --owner-ids "$ACCT"
else
  ro 13_ec2_snapshots.json ec2 describe-snapshots --region "$REGION" --owner-ids self
fi

# --- RDS / Aurora (the console-created cluster database-1) ---------------------------------------
ro 20_rds_clusters.json rds describe-db-clusters --region "$REGION"
ro 21_rds_instances.json rds describe-db-instances --region "$REGION"

# --- S3: size per project bucket -----------------------------------------------------------------
ro 30_s3_buckets.txt s3 ls
BUCKETS="$(awk '{print $3}' "$OUT/30_s3_buckets.txt" 2>/dev/null | grep -E 'edgarqa|project-1-financial-report' || true)"
echo "$BUCKETS" >"$OUT/30_s3_project_buckets.txt"
for b in $BUCKETS; do
  # --summarize prints total objects and total size; the top-level prefixes show where it sits
  ro "31_s3_${b}_summary.txt" s3 ls "s3://$b" --recursive --summarize --human-readable
  ro "32_s3_${b}_prefixes.txt" s3 ls "s3://$b/"
done

# --- ECR -----------------------------------------------------------------------------------------
ro 40_ecr_repositories.json ecr describe-repositories --region "$REGION"

# --- Budgets and Organization -------------------------------------------------------------------
if [ -n "$ACCT" ]; then
  ro 50_budgets.json budgets describe-budgets --region "$GLOBAL_REGION" --account-id "$ACCT"
fi
ro 51_organization.json organizations describe-organization --region "$GLOBAL_REGION"

# --- summary for the owner ----------------------------------------------------------------------
{
  echo "inventory $STAMP (profile $PROFILE, region $REGION)"
  echo "files:"
  ls -1 "$OUT"
  echo
  echo "failed or refused calls: $(grep -c -E '^--- FAILED|^REFUSED' "$ERR" || true)  (details in errors.txt)"
} | tee "$OUT/README.txt"

echo
echo "Next: copy the figures into docs/cloud_inventory_2026-12.md. Items the APIs may not give you"
echo "(credit balance, credit expiry, eligible services) are on the console Billing > Credits page."
