output "ecr_repository_url" {
  description = "Where `make emr-image-push` pushes the custom EMR image."
  value       = module.ecr.repository_url
}

output "emr_application_id" {
  description = "EMR Serverless application ID, for `make emr-run`."
  value       = module.emr.application_id
}

output "emr_job_role_arn" {
  description = "Execution role ARN for EMR job runs."
  value       = module.emr.job_role_arn
}

output "glue_job_role_arn" {
  description = "Execution role ARN for Glue job runs."
  value       = module.glue.job_role_arn
}

output "glue_job_names" {
  description = "Glue jobs, for `aws glue start-job-run --job-name`."
  value       = module.glue.job_names
}

output "serving_box_instance_id" {
  value = module.serving_db.instance_id
}

output "api_repository_url" {
  description = "Where the deploy workflow pushes the API image."
  value       = module.app_registry.repository_url
}

output "cloudfront_domain" {
  description = "The public URL host (https://<domain>); null while the box is disabled."
  value       = one(module.cdn[*].domain_name)
}

output "github_deploy_role_arn" {
  description = "Set as the repository variable AWS_DEPLOY_ROLE_ARN for the deploy workflow."
  value       = one(module.github_oidc[*].role_arn)
}

output "ingest_repository_url" {
  description = "Where `make ingest-image` pushes the ingestion Lambda image."
  value       = module.ingest.repository_url
}

output "ingest_serving_loads_queue_url" {
  description = "EDGARQA_SERVING_LOADS_QUEUE_URL for the box's incremental loader."
  value       = module.ingest.serving_loads_queue_url
}
