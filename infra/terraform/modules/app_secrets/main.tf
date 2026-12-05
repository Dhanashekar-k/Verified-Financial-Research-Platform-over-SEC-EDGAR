# The API's secrets in SSM Parameter Store (standard tier, SecureString: free, ADR-005/M9).
# The box reads them at deploy time (deploy/deploy.sh) into a root-only env file; the container
# never has AWS credentials (IMDS hop limit 1).
#
# The three generated secrets live in Terraform state, which is in a private encrypted S3 bucket;
# rotating one is `terraform apply -replace=...` then a redeploy (docs/runbook.md). The Anthropic key
# is NOT generated: Terraform creates an empty placeholder and ignores later changes to its value,
# so the real key is written once by hand and never enters state:
#   aws ssm put-parameter --name /edgarqa/anthropic_api_key --type SecureString --overwrite --value ...

resource "random_password" "pepper" {
  length  = 48
  special = false
}

resource "random_password" "origin_verify" {
  length  = 48
  special = false
}

resource "random_password" "admin_token" {
  length  = 40
  special = false
}

resource "aws_ssm_parameter" "pepper" {
  name        = "${var.prefix}/api_pepper"
  description = "HMAC pepper for invite codes and API keys. Changing it invalidates every key and code."
  type        = "SecureString"
  value       = random_password.pepper.result
}

resource "aws_ssm_parameter" "origin_verify" {
  name        = "${var.prefix}/origin_verify"
  description = "Secret CloudFront sends as X-Origin-Verify; the API refuses requests without it."
  type        = "SecureString"
  value       = random_password.origin_verify.result
}

resource "aws_ssm_parameter" "admin_token" {
  name        = "${var.prefix}/admin_token"
  description = "Admin token for the stub-LLM load path (X-Admin-Token)."
  type        = "SecureString"
  value       = random_password.admin_token.result
}

resource "aws_ssm_parameter" "anthropic_api_key" {
  name        = "${var.prefix}/anthropic_api_key"
  description = "EDGARQA_ANTHROPIC_API_KEY. Placeholder: set the real value by hand (see the module header)."
  type        = "SecureString"
  value       = "REPLACE_ME"

  lifecycle {
    ignore_changes = [value]
  }
}
