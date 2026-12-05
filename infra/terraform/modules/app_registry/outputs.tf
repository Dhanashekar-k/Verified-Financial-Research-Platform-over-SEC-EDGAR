output "repository_url" {
  description = "Repository URL without a tag (append :<git-sha>)."
  value       = aws_ecr_repository.api.repository_url
}

output "repository_arn" {
  description = "Repository ARN: the box may pull from it and the deploy role may push to it."
  value       = aws_ecr_repository.api.arn
}
