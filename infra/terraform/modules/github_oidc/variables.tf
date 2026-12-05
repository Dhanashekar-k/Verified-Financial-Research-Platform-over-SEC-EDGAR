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
