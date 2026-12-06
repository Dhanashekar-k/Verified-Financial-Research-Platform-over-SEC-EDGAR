variable "account_id" {
  description = "AWS account ID this environment may touch (guards against a wrong CLI profile)."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "account_id must be a 12-digit AWS account ID."
  }
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-2"
}

variable "alert_email" {
  description = "Email address that receives budget alerts."
  type        = string
}

variable "github_repo" {
  description = "GitHub repository allowed to assume the OIDC role, as owner/name."
  type        = string

  validation {
    condition     = can(regex("^[^/]+/[^/]+$", var.github_repo))
    error_message = "github_repo must look like owner/name."
  }
}

variable "emr_image_uri" {
  description = "Custom EMR image URI with tag (<ecr repository_url>:<git-sha>); empty until the image is pushed."
  type        = string
  default     = ""
}

variable "create_emr_application" {
  description = "Create the EMR Serverless application. Needs a Paid-plan account (EMR is not on the Free plan)."
  type        = bool
  default     = false
}

variable "smoke_databases" {
  description = "Throwaway Glue databases for smoke runs (e.g. [\"corpus_smoke\"]); empty otherwise."
  type        = list(string)
  default     = []
}

variable "serving_db_enabled" {
  description = "Create the M3 serving box (EC2 m7i.large). Costs money while it exists; turn off after the bench."
  type        = bool
  default     = false
}

variable "github_oidc_subject_prefix" {
  description = "Start of the GitHub token subject when the repository uses the immutable subject claim: repo:<owner>@<owner id>/<name>@<repo id>. Empty: repo:<github_repo>."
  type        = string
  default     = ""
}

variable "github_oidc_enabled" {
  description = "Create the GitHub OIDC provider and the deploy role (M9). Off removes both."
  type        = bool
  default     = true
}

variable "ingest_sec_user_agent" {
  description = "SEC_USER_AGENT for the ingestion Lambdas: a name and a contact email (SEC fair-access rules)."
  type        = string
  sensitive   = true
  default     = "edgarqa-ingest contact@example.org"
}

variable "ingest_image_tag" {
  description = "Tag of the ingest Lambda image in its ECR repository (make ingest-image). Empty: no functions, state machine or schedules yet."
  type        = string
  default     = ""
}

variable "ingest_schedule_state" {
  description = "ENABLED or DISABLED for the daily ingestion schedule (06:00 UTC, processes the previous day). ENABLED from the first apply (ADR-084)."
  type        = string
  default     = "ENABLED"
}
