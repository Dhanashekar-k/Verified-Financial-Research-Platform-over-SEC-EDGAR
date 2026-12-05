# M10 incremental ingestion (ADR-080): EventBridge Scheduler -> Step Functions -> Lambdas + SQS.
#
# No NAT gateway, no VPC: the Lambdas run outside any VPC, so their SEC and AWS calls leave
# directly, and SEC access is outbound only (nothing here accepts an inbound connection).
# Every resource carries component=ingest (project=edgarqa and env come from the provider's
# default_tags), which is the tag Cost Explorer filters on for the cost of this path.

locals {
  name       = "edgarqa-ingest"
  deploy     = var.image_tag != ""
  bucket_arn = "arn:aws:s3:::${var.lake_bucket_name}"
  tags       = { component = "ingest" }

  # The state machine's ARN is built from its name so that discover can be told it without a
  # dependency cycle (the machine needs the function ARNs).
  sm_name = "${local.name}-daily"
  sm_arn  = "arn:aws:states:${var.region}:${var.account_id}:stateMachine:${local.sm_name}"

  glue_arns = [
    "arn:aws:glue:${var.region}:${var.account_id}:catalog",
    "arn:aws:glue:${var.region}:${var.account_id}:database/${var.glue_database}",
    "arn:aws:glue:${var.region}:${var.account_id}:table/${var.glue_database}/*",
  ]

  # One entry per function. `rate` is the SecClient rate that function is configured with.
  functions = {
    discover = {
      handler = "pipelines.ingest.handlers.discover", memory = 1024, timeout = 300
      rate    = var.sec_requests.phase_rate, concurrency = 1
    }
    process_filing = {
      handler = "pipelines.ingest.handlers.process_filing", memory = 3008, timeout = 300
      rate    = var.sec_requests.workers_rate, concurrency = var.sec_requests.workers_concurrency
    }
    drain = {
      handler = "pipelines.ingest.handlers.drain", memory = 256, timeout = 60
      rate    = 0, concurrency = 1
    }
    merge = {
      handler = "pipelines.ingest.handlers.merge", memory = 3008, timeout = 900
      rate    = 0, concurrency = 1
    }
    companyfacts = {
      handler = "pipelines.ingest.handlers.companyfacts", memory = 3008, timeout = 900
      rate    = var.sec_requests.phase_rate, concurrency = 1
    }
    probe = {
      handler = "pipelines.ingest.handlers.probe", memory = 256, timeout = 120
      rate    = var.sec_requests.probe_rate, concurrency = 1
    }
  }
  active = local.deploy ? local.functions : {}
}

# ------------------------------------------------------------------ the image repository

resource "aws_ecr_repository" "ingest" {
  name                 = local.name
  image_tag_mutability = "IMMUTABLE" # tags are git SHAs; a tag is never overwritten
  tags                 = local.tags

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_ecr_lifecycle_policy" "ingest" {
  repository = aws_ecr_repository.ingest.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last ${var.ecr_keep_images} images."
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = var.ecr_keep_images }
      action       = { type = "expire" }
    }]
  })
}

# ------------------------------------------------------------------ queues

resource "aws_sqs_queue" "filings_dlq" {
  name                      = "${local.name}-filings-dlq"
  message_retention_seconds = 1209600 # 14 days: time to look before they expire
  sqs_managed_sse_enabled   = true
  tags                      = local.tags
}

resource "aws_sqs_queue" "filings" {
  name = "${local.name}-filings"
  # A function's timeout is 300 s; AWS advises a visibility timeout of at least six times it so a
  # slow attempt is not delivered twice at once.
  visibility_timeout_seconds = 1800
  message_retention_seconds  = 345600
  sqs_managed_sse_enabled    = true
  tags                       = local.tags

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.filings_dlq.arn
    maxReceiveCount     = 3 # the third failure's next delivery goes to the DLQ
  })
}

resource "aws_sqs_queue" "serving_loads_dlq" {
  name                      = "${local.name}-serving-loads-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
  tags                      = local.tags
}

resource "aws_sqs_queue" "serving_loads" {
  name                       = "${local.name}-serving-loads"
  visibility_timeout_seconds = 300 # the loader asks for 300 s per message
  message_retention_seconds  = 1209600
  sqs_managed_sse_enabled    = true
  tags                       = local.tags

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.serving_loads_dlq.arn
    maxReceiveCount     = 5
  })
}

# ------------------------------------------------------------------ alerts

resource "aws_sns_topic" "alerts" {
  name = "${local.name}-alerts"
  tags = local.tags
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email # the recipient confirms once from the mail SNS sends
}

data "aws_iam_policy_document" "alerts" {
  # EventBridge (the state-machine failure rule) publishes to the topic.
  statement {
    sid       = "EventBridgePublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alerts.arn]
    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
  }

  # CloudWatch alarms of this account publish to the topic.
  statement {
    sid       = "AlarmsPublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.alerts.arn]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "alerts" {
  arn    = aws_sns_topic.alerts.arn
  policy = data.aws_iam_policy_document.alerts.json
}

resource "aws_cloudwatch_metric_alarm" "filings_dlq" {
  alarm_name          = "${local.name}-filings-dlq-not-empty"
  alarm_description   = "A filing failed three times and is in the DLQ (M10). Read the message, fix the cause, redrive."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.filings_dlq.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  tags                = local.tags
}

resource "aws_cloudwatch_metric_alarm" "serving_loads_dlq" {
  alarm_name          = "${local.name}-serving-loads-dlq-not-empty"
  alarm_description   = "A delta could not be applied to the serving database five times (M10)."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.serving_loads_dlq.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  tags                = local.tags
}

# A failed, timed-out or aborted execution of the daily state machine mails the same topic.
resource "aws_cloudwatch_event_rule" "execution_failed" {
  name        = "${local.name}-execution-failed"
  description = "The daily ingestion state machine did not finish."
  tags        = local.tags
  event_pattern = jsonencode({
    source        = ["aws.states"]
    "detail-type" = ["Step Functions Execution Status Change"]
    detail = {
      status          = ["FAILED", "TIMED_OUT", "ABORTED"]
      stateMachineArn = [local.sm_arn]
    }
  })
}

resource "aws_cloudwatch_event_target" "execution_failed" {
  rule = aws_cloudwatch_event_rule.execution_failed.name
  arn  = aws_sns_topic.alerts.arn
}

# ------------------------------------------------------------------ functions

resource "aws_cloudwatch_log_group" "fn" {
  for_each          = local.functions
  name              = "/aws/lambda/${local.name}-${each.key}"
  retention_in_days = var.log_retention_days
  tags              = local.tags
}

data "aws_iam_policy_document" "lambda_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "fn" {
  for_each           = local.functions
  name               = "${local.name}-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.lambda_trust.json
  tags               = local.tags
}

locals {
  # Statements every function needs: write its own log stream; and S3 ListBucket, without which a
  # missing key answers 403 instead of 404 and `exists()` breaks (pipelines/common/object_store.py).
  common_statements = {
    for k in keys(local.functions) : k => [
      {
        Sid      = "OwnLogs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = ["${aws_cloudwatch_log_group.fn[k].arn}:*"]
      },
      {
        Sid      = "ListLake"
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
        Resource = [local.bucket_arn]
      },
    ]
  }

  s3_ingest_log = ["${local.bucket_arn}/ingest/log/*"]

  # Iceberg tables: read the metadata and data files under the warehouse, commit through Glue.
  glue_read = [
    {
      Sid      = "GlueRead"
      Effect   = "Allow"
      Action   = ["glue:GetDatabase", "glue:GetTable", "glue:GetTables"]
      Resource = local.glue_arns
    },
    {
      Sid      = "WarehouseRead"
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = ["${local.bucket_arn}/warehouse/*"]
    },
  ]
  glue_write = concat(local.glue_read, [
    {
      Sid      = "GlueCommit"
      Effect   = "Allow"
      Action   = ["glue:UpdateTable"]
      Resource = local.glue_arns
    },
    {
      Sid      = "WarehouseWrite"
      Effect   = "Allow"
      Action   = ["s3:PutObject"]
      Resource = ["${local.bucket_arn}/warehouse/*"]
    },
  ])

  # What each function may do beyond the common statements. SEC access is outbound HTTP only and
  # needs no IAM.
  extra_statements = {
    discover = concat(local.glue_read, [
      { Sid = "TrackedCiks", Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${local.bucket_arn}/${var.tracked_ciks_key}"] },
      { Sid = "ReadDone", Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${local.bucket_arn}/ingest/done/*"] },
      { Sid = "WriteManifest", Effect = "Allow", Action = ["s3:PutObject"], Resource = ["${local.bucket_arn}/ingest/manifests/*", "${local.bucket_arn}/ingest/done/*"] },
      # a rerun clears the failure marker of an accession it re-enqueues
      { Sid = "ClearFailureMarkers", Effect = "Allow", Action = ["s3:DeleteObject"], Resource = ["${local.bucket_arn}/ingest/staging/*"] },
      { Sid = "LogRecords", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = local.s3_ingest_log },
      { Sid = "FillQueue", Effect = "Allow", Action = ["sqs:SendMessage"], Resource = [aws_sqs_queue.filings.arn] },
      { Sid = "SingleExecutionGuard", Effect = "Allow", Action = ["states:ListExecutions"], Resource = [local.sm_arn] },
    ])
    process_filing = [
      { Sid = "RawAndStaging", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"], Resource = ["${local.bucket_arn}/raw/filings/*", "${local.bucket_arn}/ingest/staging/*"] },
      { Sid = "LogRecords", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = local.s3_ingest_log },
      { Sid = "EventSourceMapping", Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"], Resource = [aws_sqs_queue.filings.arn] },
    ]
    drain = [
      { Sid = "ReadManifestAndStaging", Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${local.bucket_arn}/ingest/manifests/*", "${local.bucket_arn}/ingest/staging/*"] },
      { Sid = "CountQueue", Effect = "Allow", Action = ["sqs:GetQueueAttributes"], Resource = [aws_sqs_queue.filings.arn] },
      { Sid = "PeekDlq", Effect = "Allow", Action = ["sqs:ReceiveMessage"], Resource = [aws_sqs_queue.filings_dlq.arn] },
    ]
    merge = concat(local.glue_write, [
      { Sid = "ReadStaging", Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${local.bucket_arn}/ingest/manifests/*", "${local.bucket_arn}/ingest/staging/*"] },
      { Sid = "WriteDeltas", Effect = "Allow", Action = ["s3:PutObject"], Resource = ["${local.bucket_arn}/exports/serving/incremental/*"] },
      { Sid = "LogRecords", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = local.s3_ingest_log },
      { Sid = "NotifyLoader", Effect = "Allow", Action = ["sqs:SendMessage"], Resource = [aws_sqs_queue.serving_loads.arn] },
    ])
    companyfacts = concat(local.glue_write, [
      { Sid = "ReadStaging", Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${local.bucket_arn}/ingest/manifests/*", "${local.bucket_arn}/ingest/staging/*"] },
      { Sid = "WriteDeltasAndDone", Effect = "Allow", Action = ["s3:PutObject"], Resource = ["${local.bucket_arn}/exports/serving/incremental/*", "${local.bucket_arn}/ingest/done/*"] },
      { Sid = "LogRecords", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = local.s3_ingest_log },
      { Sid = "NotifyLoader", Effect = "Allow", Action = ["sqs:SendMessage"], Resource = [aws_sqs_queue.serving_loads.arn] },
    ])
    probe = [
      { Sid = "FirstSeen", Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = ["${local.bucket_arn}/ingest/first_seen/*"] },
    ]
  }
}

resource "aws_iam_role_policy" "fn" {
  for_each = local.functions
  name     = "least-privilege"
  role     = aws_iam_role.fn[each.key].id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = concat(local.common_statements[each.key], local.extra_statements[each.key])
  })
}

resource "aws_lambda_function" "fn" {
  for_each      = local.active
  function_name = "${local.name}-${each.key}"
  role          = aws_iam_role.fn[each.key].arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.ingest.repository_url}:${var.image_tag}"
  architectures = ["arm64"]
  memory_size   = each.value.memory
  timeout       = each.value.timeout
  # Outside any VPC (the project allows no NAT gateway): the function has no network block.
  reserved_concurrent_executions = var.apply_reserved_concurrency ? each.value.concurrency : -1
  tags                           = local.tags

  image_config {
    command = [each.value.handler]
  }

  environment {
    variables = {
      SEC_USER_AGENT                         = var.sec_user_agent
      EDGARQA_INGEST_LAKE_BUCKET             = var.lake_bucket_name
      EDGARQA_INGEST_TRACKED_CIKS_KEY        = var.tracked_ciks_key
      EDGARQA_INGEST_FILINGS_QUEUE_URL       = aws_sqs_queue.filings.url
      EDGARQA_INGEST_FILINGS_DLQ_URL         = aws_sqs_queue.filings_dlq.url
      EDGARQA_INGEST_SERVING_LOADS_QUEUE_URL = aws_sqs_queue.serving_loads.url
      EDGARQA_INGEST_STATE_MACHINE_ARN       = each.key == "discover" ? local.sm_arn : ""
      EDGARQA_INGEST_NAMESPACE               = var.glue_database
      EDGARQA_INGEST_REGION                  = var.region
      EDGARQA_INGEST_SEC_RATE                = tostring(each.value.rate > 0 ? each.value.rate : 1)
    }
  }

  depends_on = [aws_cloudwatch_log_group.fn, aws_iam_role_policy.fn]
}

# SQS -> process_filing: one filing per invocation, at most two at a time.
resource "aws_lambda_event_source_mapping" "filings" {
  count            = local.deploy ? 1 : 0
  event_source_arn = aws_sqs_queue.filings.arn
  function_name    = aws_lambda_function.fn["process_filing"].arn
  batch_size       = 1

  scaling_config {
    maximum_concurrency = var.sec_requests.workers_concurrency
  }
}

# ------------------------------------------------------------------ the state machine

data "aws_iam_policy_document" "sfn_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "sfn" {
  name               = "${local.name}-sfn"
  assume_role_policy = data.aws_iam_policy_document.sfn_trust.json
  tags               = local.tags
}

resource "aws_iam_role_policy" "sfn" {
  count = local.deploy ? 1 : 0
  name  = "invoke-the-four-states"
  role  = aws_iam_role.sfn.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "InvokeStateFunctions"
      Effect = "Allow"
      Action = ["lambda:InvokeFunction"]
      Resource = flatten([
        for k in ["discover", "drain", "merge", "companyfacts"] : [
          aws_lambda_function.fn[k].arn, "${aws_lambda_function.fn[k].arn}:*",
        ]
      ])
    }]
  })
}

resource "aws_sfn_state_machine" "daily" {
  count    = local.deploy ? 1 : 0
  name     = local.sm_name
  role_arn = aws_iam_role.sfn.arn
  type     = "STANDARD"
  tags     = local.tags
  definition = templatefile("${path.module}/state_machine.asl.json.tftpl", {
    discover_arn     = aws_lambda_function.fn["discover"].arn
    drain_arn        = aws_lambda_function.fn["drain"].arn
    merge_arn        = aws_lambda_function.fn["merge"].arn
    companyfacts_arn = aws_lambda_function.fn["companyfacts"].arn
  })
}

# ------------------------------------------------------------------ schedules

data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_trust.json
  tags               = local.tags
}

resource "aws_iam_role_policy" "scheduler" {
  count = local.deploy ? 1 : 0
  name  = "start-the-machine-and-the-probe"
  role  = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Sid = "StartDaily", Effect = "Allow", Action = ["states:StartExecution"], Resource = [aws_sfn_state_machine.daily[0].arn] },
      { Sid = "InvokeProbe", Effect = "Allow", Action = ["lambda:InvokeFunction"], Resource = [aws_lambda_function.fn["probe"].arn] },
    ]
  })
}

resource "aws_scheduler_schedule" "daily" {
  count               = local.deploy ? 1 : 0
  name                = "${local.name}-daily"
  description         = "Start the daily ingestion run (the day before the scheduled time, plus the lookback)."
  schedule_expression = var.schedule_expression
  state               = var.schedule_state

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_sfn_state_machine.daily[0].arn
    role_arn = aws_iam_role.scheduler.arn
    # The scheduler fills in the placeholder with the scheduled time (not the time it ran).
    input = "{\"scheduled_time\": \"<aws.scheduler.scheduled-time>\"}"
  }
}

resource "aws_scheduler_schedule" "probe" {
  count               = local.deploy ? 1 : 0
  name                = "${local.name}-probe"
  description         = "Hourly: log the first time the daily index answers 200 (the M10 decision gate)."
  schedule_expression = "rate(1 hour)"
  state               = var.probe_schedule_state

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.fn["probe"].arn
    role_arn = aws_iam_role.scheduler.arn
    input    = "{}"
  }
}

# ------------------------------------------------------------------ the serving box's loader

resource "aws_iam_role_policy" "box_loader" {
  count = var.serving_box_role_name != "" ? 1 : 0
  name  = "incremental-loader"
  role  = var.serving_box_role_name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadLoadMessages"
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes", "sqs:ChangeMessageVisibility"]
        Resource = [aws_sqs_queue.serving_loads.arn]
      },
      {
        Sid      = "ReadDeltas"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${local.bucket_arn}/exports/serving/incremental/*"]
      },
      {
        Sid      = "LogMirror"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = local.s3_ingest_log
      },
      {
        # Without s3:ListBucket on the bucket itself a missing key answers 403, not 404: the first
        # mirror write of an accession would fail after the database commit. The serving_db policy
        # lists only exports/ and artifacts/.
        Sid      = "ListForMissingKeys"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [local.bucket_arn]
      },
    ]
  })
}
