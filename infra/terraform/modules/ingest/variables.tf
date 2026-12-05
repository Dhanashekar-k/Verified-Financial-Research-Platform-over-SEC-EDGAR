variable "account_id" {
  description = "AWS account ID (scopes ARNs)."
  type        = string
}

variable "region" {
  description = "AWS region."
  type        = string
}

variable "lake_bucket_name" {
  description = "The lake bucket: raw HTML, staging, manifests, delta exports and the Iceberg warehouse."
  type        = string
}

variable "glue_database" {
  description = "Glue database holding the curated Iceberg tables the merge step writes (filings, chunks, chunk_embeddings, facts). Use a smoke database for a first run."
  type        = string
  default     = "curated"
}

variable "alert_email" {
  description = "Receives the DLQ alarm and the state-machine failure mail. SNS sends a confirmation link that must be clicked once."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "alert_email must look like name@example.org."
  }
}

variable "sec_user_agent" {
  description = "SEC_USER_AGENT for the Lambdas: a name and a contact email (SEC fair-access rules). Stored as a Lambda environment variable, so it is visible to anyone who can read the function configuration."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("@", var.sec_user_agent))
    error_message = "sec_user_agent must contain a contact email."
  }
}

variable "image_tag" {
  description = "Tag of the Lambda image in the ingest ECR repository. Empty: only the repository, queues, topic and IAM are created (apply once, push the image, then set the tag)."
  type        = string
  default     = ""
}

variable "sec_requests" {
  description = <<-EOT
    SEC request budget (Hard rule 9: at most 8 requests a second in TOTAL). Every function builds its
    own SecClient at its own rate; concurrency x rate is the most it can send.
      workers  process_filing: reserved concurrency x requests per second each
      phase    discover or companyfacts: never both at once (discover finishes before the first
               companyfacts of an execution starts), but EITHER can overlap the workers: discover
               enqueues every open day's filings before it reads the next day's submissions, and a
               day's companyfacts runs while later days' filings are still being processed
      probe    the hourly "has the index appeared" check, which can overlap anything
    The worst case is therefore workers + phase + probe, and the validation below requires it to be
    at most 8.
  EOT
  type = object({
    workers_concurrency = number
    workers_rate        = number
    phase_rate          = number
    probe_rate          = number
  })
  default = {
    workers_concurrency = 2
    workers_rate        = 2
    phase_rate          = 3
    probe_rate          = 0.5
  }

  validation {
    condition     = var.sec_requests.workers_rate <= 4 && var.sec_requests.workers_concurrency >= 1
    error_message = "Each worker may send at most 4 requests a second."
  }

  validation {
    condition = (
      var.sec_requests.workers_concurrency * var.sec_requests.workers_rate +
      var.sec_requests.phase_rate + var.sec_requests.probe_rate <= 8
    )
    error_message = "Total SEC request rate would exceed 8 per second (workers + discover/companyfacts + probe)."
  }
}

variable "apply_reserved_concurrency" {
  description = "Set reserved concurrency on the functions. A new account whose total concurrency limit is low (the default is 10 on some) is refused: Lambda must keep 10 unreserved. The event source mapping's maximum concurrency of 2 still caps the workers either way."
  type        = bool
  default     = true
}

variable "schedule_expression" {
  description = "When the daily run starts (UTC), fixed at 06:00: early morning, after the previous day's index is out (EDGAR builds it in the evening US Eastern, 02:00 to 03:00 UTC). The run processes the day BEFORE the scheduled time plus any not-done day of the lookback window (ADR-084). The hourly probe keeps writing ingest/first_seen/*.json so the time can be checked against what was seen."
  type        = string
  default     = "cron(0 6 * * ? *)"
}

variable "schedule_state" {
  description = "ENABLED or DISABLED. Default ENABLED, from the first apply that creates the schedule (ADR-084): a day that is not done is retried by the lookback window, and every step is idempotent."
  type        = string
  default     = "ENABLED"

  validation {
    condition     = contains(["ENABLED", "DISABLED"], var.schedule_state)
    error_message = "schedule_state must be ENABLED or DISABLED."
  }
}

variable "probe_schedule_state" {
  description = "ENABLED or DISABLED for the hourly first-seen probe (2 requests an hour)."
  type        = string
  default     = "ENABLED"
}

variable "tracked_ciks_key" {
  description = "S3 key (in the lake bucket) of tracked_ciks.csv: cik,ticker,name from `make export-companies`."
  type        = string
  default     = "reference/tracked_ciks.csv"
}

variable "serving_box_role_name" {
  description = "Name of the serving box's instance role (modules/serving_db): it gets read access to the serving-loads queue and the ingest log. Empty: no policy is attached."
  type        = string
  default     = ""
}

variable "log_retention_days" {
  description = "CloudWatch log retention for every function."
  type        = number
  default     = 7
}

variable "ecr_keep_images" {
  description = "How many images the repository keeps."
  type        = number
  default     = 5
}
