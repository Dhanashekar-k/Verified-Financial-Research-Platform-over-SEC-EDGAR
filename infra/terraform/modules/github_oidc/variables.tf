variable "github_repo" {
  description = "GitHub repository allowed to assume the role, as owner/name."
  type        = string
}

variable "account_id" {
  description = "AWS account ID, scopes the SSM and EC2 resources."
  type        = string
}

variable "region" {
  description = "AWS region."
  type        = string
}

variable "ecr_repository_arn" {
  description = "The API image repository the workflow pushes to."
  type        = string
}

variable "lake_bucket_arn" {
  description = "The lake bucket the workflow writes the release bundle into (artifacts/serving/releases/)."
  type        = string
}

variable "oidc_subject_prefix" {
  description = "The start of the token subject, for a repository on GitHub's immutable subject claim: repo:<owner>@<owner id>/<name>@<repo id> (see `gh api repos/<owner>/<name>/actions/oidc/customization/sub`). Empty: repo:<github_repo>."
  type        = string
  default     = ""
}
