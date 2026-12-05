output "domain_name" {
  description = "The public URL host (https://<domain_name>)."
  value       = aws_cloudfront_distribution.this.domain_name
}

output "distribution_id" {
  value = aws_cloudfront_distribution.this.id
}
