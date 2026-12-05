# The M3 serving box (ADR-034): one x86_64 EC2 instance running Postgres 17 + pgvector in Docker.
# Loader and bench run ON the box through SSM, so no inbound port is ever opened and the HNSW
# build is not tied to anyone's laptop session. Everything here is gated by var.enabled.
#
# M9 hardening (ADR-072): no SSH key and no port 22 (SSM Session Manager only); IMDSv2 required with
# hop limit 1 (no container can reach the instance role); port 80 open ONLY to CloudFront's
# origin-facing prefix list; an Elastic IP so the CloudFront origin name survives stop and start;
# least-privilege reads of the API's secrets and image. The user_data is unchanged on purpose
# (a changed user_data would replace a loaded box): Docker's compose plugin and the release
# bundle are installed by deploy/deploy.sh over SSM.

locals {
  count_if_enabled = var.enabled ? 1 : 0
  bucket_arn       = "arn:aws:s3:::${var.lake_bucket_name}"
}

data "aws_ssm_parameter" "al2023" {
  count = local.count_if_enabled
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

data "aws_vpc" "default" {
  count   = local.count_if_enabled
  default = true
}

data "aws_subnets" "default" {
  count = local.count_if_enabled
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default[0].id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

# CloudFront's origin-facing addresses, maintained by AWS (about 55 entries; each counts toward the
# security group's rule quota, default 60 inbound rules).
data "aws_ec2_managed_prefix_list" "cloudfront" {
  count = local.count_if_enabled
  name  = "com.amazonaws.global.cloudfront.origin-facing"
}

# Inbound: port 80 from CloudFront only, nothing else (no 22, no 5432, no 16686). SSM Session
# Manager and the SSM agent need only outbound HTTPS.
resource "aws_security_group" "box" {
  count = local.count_if_enabled
  name  = "edgarqa-serving-box"
  # The description is ForceNew and the group is in use by the loaded box: it keeps its original text
  # (it predates the CloudFront rule below) so that this change is an in-place update.
  description = "Serving box: no inbound, outbound only"
  vpc_id      = data.aws_vpc.default[0].id

  ingress {
    description     = "HTTP from CloudFront origin-facing addresses only"
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront[0].id]
  }

  # HTTPS only: the SSM agent, S3, the dnf repositories, Docker Hub, PyPI and GitHub (uv's Python
  # download) all use 443. DNS goes to the VPC resolver, which security groups do not filter.
  egress {
    description = "Outbound HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

data "aws_iam_policy_document" "trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "box" {
  count              = local.count_if_enabled
  name               = "edgarqa-serving-box"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

# Lets the SSM agent register the instance and run commands (managed policy, no data access).
resource "aws_iam_role_policy_attachment" "ssm" {
  count      = local.count_if_enabled
  role       = aws_iam_role.box[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "data" {
  # Read the export, the code bundle and the embedding model; nothing else in the lake.
  statement {
    sid     = "ReadExportsCodeModel"
    effect  = "Allow"
    actions = ["s3:GetObject"]
    resources = [
      "${local.bucket_arn}/exports/*",
      "${local.bucket_arn}/artifacts/serving/*",
      "${local.bucket_arn}/artifacts/models/*",
    ]
  }

  statement {
    sid       = "ListThoseKeys"
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = [local.bucket_arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["exports/*", "artifacts/serving/*", "artifacts/models/*"]
    }
  }

  # Needed by S3 clients to resolve the bucket's region; the action has no prefix condition key.
  statement {
    sid       = "BucketLocation"
    effect    = "Allow"
    actions   = ["s3:GetBucketLocation"]
    resources = [local.bucket_arn]
  }

  # The nightly pg_dump of the tables that cannot be rebuilt from the export (tenants, api_keys,
  # invite_codes, usage_log, feedback) goes here; write-only.
  statement {
    sid       = "WriteBackups"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${local.bucket_arn}/backups/*"]
  }

  # `docker login` to ECR returns a token for the account's registry; the action has no resource scope.
  statement {
    sid       = "EcrLogin"
    effect    = "Allow"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  # Pull (never push) the API image, from its own repository only.
  dynamic "statement" {
    for_each = var.ecr_repository_arn == "" ? [] : [1]
    content {
      sid    = "PullApiImage"
      effect = "Allow"
      actions = [
        "ecr:BatchGetImage",
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchCheckLayerAvailability",
      ]
      resources = [var.ecr_repository_arn]
    }
  }

  # deploy.sh reads the API's secrets at deploy time. SecureStrings use the AWS managed key
  # aws/ssm, whose key policy already lets principals of this account decrypt through SSM, so
  # no kms:Decrypt statement is granted.
  statement {
    sid       = "ReadApiParameters"
    effect    = "Allow"
    actions   = ["ssm:GetParameter", "ssm:GetParametersByPath"]
    resources = ["arn:aws:ssm:${var.region}:${var.account_id}:parameter${var.ssm_prefix}/*"]
  }

  # Load and bench reports go here so they can be read without SSM output limits.
  statement {
    sid       = "WriteServingMetrics"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${local.bucket_arn}/metrics/serving/*"]
  }
}

resource "aws_iam_role_policy" "data" {
  count  = local.count_if_enabled
  name   = "edgarqa-serving-box-data"
  role   = aws_iam_role.box[0].id
  policy = data.aws_iam_policy_document.data.json
}

resource "aws_iam_instance_profile" "box" {
  count = local.count_if_enabled
  name  = "edgarqa-serving-box"
  role  = aws_iam_role.box[0].name
}

resource "aws_instance" "box" {
  count                       = local.count_if_enabled
  ami                         = data.aws_ssm_parameter.al2023[0].value
  instance_type               = var.instance_type
  subnet_id                   = sort(data.aws_subnets.default[0].ids)[0]
  vpc_security_group_ids      = [aws_security_group.box[0].id]
  iam_instance_profile        = aws_iam_instance_profile.box[0].name
  associate_public_ip_address = true # outbound SSM and Docker Hub without a NAT gateway (none, ever)

  metadata_options {
    http_tokens                 = "required" # IMDSv2 only
    http_put_response_hop_limit = 1          # host processes only: no container can reach the role
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.volume_gb
    encrypted             = true
    delete_on_termination = true # the corpus is rebuildable from the S3 export
  }

  user_data = <<-EOT
    #!/bin/bash
    set -euxo pipefail
    dnf install -y docker
    systemctl enable --now docker
    curl -LsSf https://astral.sh/uv/0.10.8/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
    mkdir -p /opt/edgarqa /var/lib/edgarqa/pgdata
    touch /opt/edgarqa/bootstrap.done
  EOT

  tags = {
    Name = "edgarqa-serving-box"
  }

  lifecycle {
    # A newer AMI must not replace a loaded box. associate_public_ip_address: a stopped instance
    # reads as false and the flag forces replacement; the Elastic IP below is the public address.
    ignore_changes = [ami, associate_public_ip_address]
  }
}

# A stable public name for the CloudFront origin: a plain public address changes on every stop and
# start. Billed like any public IPv4 address while the instance runs and also while it is stopped;
# `make destroy-compute` removes it (a leftover Elastic IP keeps costing money).
resource "aws_eip" "box" {
  count    = local.count_if_enabled
  instance = aws_instance.box[0].id
  domain   = "vpc"

  tags = {
    Name = "edgarqa-serving-box"
  }
}
