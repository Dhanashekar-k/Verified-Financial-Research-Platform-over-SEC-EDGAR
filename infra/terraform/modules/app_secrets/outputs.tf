output "origin_verify_secret" {
  description = "The value CloudFront sends as X-Origin-Verify."
  value       = random_password.origin_verify.result
  sensitive   = true
}
