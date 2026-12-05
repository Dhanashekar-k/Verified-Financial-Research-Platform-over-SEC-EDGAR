output "instance_id" {
  description = "The serving box instance id (empty when disabled)."
  value       = var.enabled ? aws_instance.box[0].id : null
}

output "role_arn" {
  value = var.enabled ? aws_iam_role.box[0].arn : null
}

output "role_name" {
  description = "The box's instance role name (null when disabled): the ingest module attaches the incremental loader's read policy to it."
  value       = var.enabled ? aws_iam_role.box[0].name : null
}

output "public_dns" {
  description = "The Elastic IP's public DNS name: the CloudFront origin (null when disabled)."
  value       = var.enabled ? aws_eip.box[0].public_dns : null
}

output "public_ip" {
  value = var.enabled ? aws_eip.box[0].public_ip : null
}
