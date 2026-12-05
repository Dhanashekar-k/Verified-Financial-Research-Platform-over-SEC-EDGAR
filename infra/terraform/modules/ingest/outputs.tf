output "repository_url" {
  description = "ECR repository URL, without a tag: push the Lambda image here as <repository_url>:<git-sha>."
  value       = aws_ecr_repository.ingest.repository_url
}

output "repository_name" {
  value = aws_ecr_repository.ingest.name
}

output "filings_queue_url" {
  value = aws_sqs_queue.filings.url
}

output "filings_dlq_url" {
  value = aws_sqs_queue.filings_dlq.url
}

output "serving_loads_queue_url" {
  description = "The queue the box's loader long-polls (EDGARQA_SERVING_LOADS_QUEUE_URL)."
  value       = aws_sqs_queue.serving_loads.url
}

output "state_machine_arn" {
  description = "Empty until image_tag is set."
  value       = local.deploy ? aws_sfn_state_machine.daily[0].arn : null
}

output "alerts_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "function_names" {
  value = [for k in keys(local.active) : "${local.name}-${k}"]
}
