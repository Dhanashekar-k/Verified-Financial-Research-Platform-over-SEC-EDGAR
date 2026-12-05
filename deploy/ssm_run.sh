#!/usr/bin/env bash
# Run a shell script on an instance with SSM Run Command and wait for it (used by the deploy
# workflow; needs ssm:SendCommand, ssm:GetCommandInvocation and jq).
#
#   ssm_run.sh <instance-id> <script-file> [timeout-seconds]
#
# Prints the command's output. Exit 0 only when SSM reports Success; any other final status
# (Failed, TimedOut, Cancelled) prints it and exits 1. The output SSM keeps is capped at about
# 24,000 characters: deploy.sh prints only what a person needs.
set -euo pipefail
INSTANCE="${1:?usage: ssm_run.sh <instance-id> <script-file> [timeout-seconds]}"
SCRIPT="${2:?script file}"
TIMEOUT="${3:-1200}"

params="$(mktemp)"
jq -n --rawfile c "$SCRIPT" --arg t "$TIMEOUT" '{commands: [$c], executionTimeout: [$t]}' > "$params"
COMMAND_ID=$(aws ssm send-command --instance-ids "$INSTANCE" --document-name AWS-RunShellScript \
  --comment "edgarqa deploy" --parameters "file://$params" --query Command.CommandId --output text)
echo "SSM command $COMMAND_ID on $INSTANCE"

deadline=$(( $(date +%s) + TIMEOUT + 60 ))
status=Pending
while [ "$(date +%s)" -lt "$deadline" ]; do
  sleep "${SSM_POLL_SECONDS:-5}"
  status=$(aws ssm get-command-invocation --command-id "$COMMAND_ID" --instance-id "$INSTANCE" \
    --query Status --output text 2>/dev/null || echo Pending)
  case "$status" in Pending|InProgress|Delayed) continue ;; *) break ;; esac
done

aws ssm get-command-invocation --command-id "$COMMAND_ID" --instance-id "$INSTANCE" \
  --query '[StandardOutputContent, StandardErrorContent]' --output text || true
echo "SSM status: $status"
[ "$status" = "Success" ]
