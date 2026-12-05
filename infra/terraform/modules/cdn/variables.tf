variable "origin_domain" {
  description = "The serving box's public DNS name (its Elastic IP): CloudFront needs a name, not an address."
  type        = string
}

variable "origin_verify_secret" {
  description = "Sent as X-Origin-Verify on every origin request; the API refuses requests without it."
  type        = string
  sensitive   = true
}

variable "ssm_prefix" {
  description = "SSM parameter path prefix for the cors_origin parameter."
  type        = string
  default     = "/edgarqa"
}
