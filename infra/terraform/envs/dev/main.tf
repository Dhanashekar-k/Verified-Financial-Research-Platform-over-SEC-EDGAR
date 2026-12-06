module "lake" {
  source     = "../../modules/lake"
  account_id = var.account_id
}

module "budgets" {
  source      = "../../modules/budgets"
  alert_email = var.alert_email
}

module "cost_guardrails" {
  source      = "../../modules/cost_guardrails"
  alert_email = var.alert_email
}

module "github_oidc" {
  count               = var.github_oidc_enabled ? 1 : 0
  source              = "../../modules/github_oidc"
  github_repo         = var.github_repo
  oidc_subject_prefix = var.github_oidc_subject_prefix
  account_id          = var.account_id
  region              = var.region
  ecr_repository_arn  = module.app_registry.repository_arn
  lake_bucket_arn     = module.lake.bucket_arn
}

module "ecr" {
  source     = "../../modules/ecr"
  account_id = var.account_id
  region     = var.region
}

module "glue" {
  source              = "../../modules/glue"
  account_id          = var.account_id
  region              = var.region
  lake_bucket_name    = module.lake.bucket_name
  glue_database_names = values(module.lake.glue_database_names)
  smoke_databases     = var.smoke_databases
}

module "athena" {
  source           = "../../modules/athena"
  lake_bucket_name = module.lake.bucket_name
}

module "emr" {
  source              = "../../modules/emr"
  account_id          = var.account_id
  region              = var.region
  lake_bucket_name    = module.lake.bucket_name
  glue_database_names = values(module.lake.glue_database_names)
  image_uri           = var.emr_image_uri
  create_application  = var.create_emr_application
}

module "serving_db" {
  source             = "../../modules/serving_db"
  enabled            = var.serving_db_enabled
  lake_bucket_name   = module.lake.bucket_name
  account_id         = var.account_id
  region             = var.region
  ecr_repository_arn = module.app_registry.repository_arn
}

# M9: the API image repository, the API's secrets, and CloudFront in front of the box.
module "app_registry" {
  source = "../../modules/app_registry"
}

module "app_secrets" {
  source = "../../modules/app_secrets"
}

module "cdn" {
  count                = var.serving_db_enabled ? 1 : 0
  source               = "../../modules/cdn"
  origin_domain        = module.serving_db.public_dns
  origin_verify_secret = module.app_secrets.origin_verify_secret
}

# M10: incremental ingestion (ADR-080). Daily Scheduler -> Step Functions -> Lambdas + SQS; the
# box's loader long-polls the serving-loads queue. The repository, queues, topic and IAM exist
# with ingest_image_tag = ""; the functions, state machine and schedules appear once an image
# has been pushed and the tag is set.
module "ingest" {
  source                = "../../modules/ingest"
  account_id            = var.account_id
  region                = var.region
  lake_bucket_name      = module.lake.bucket_name
  alert_email           = var.alert_email
  sec_user_agent        = var.ingest_sec_user_agent
  image_tag             = var.ingest_image_tag
  schedule_state        = var.ingest_schedule_state
  serving_box_role_name = var.serving_db_enabled ? module.serving_db.role_name : ""
}
