locals {
  # The token's subject starts with `repo:<owner>/<name>`, or, for a repository on GitHub's
  # immutable subject claim, `repo:<owner>@<owner id>/<name>@<repo id>` (the ids survive a rename
  # or a re-created repository, so a stranger cannot take the name over). With a prefix set, only
  # the prefix is trusted: the by-name form is not added next to it.
  sub_prefix = var.oidc_subject_prefix != "" ? var.oidc_subject_prefix : "repo:${var.github_repo}"
}

data "aws_iam_policy_document" "trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Only this repo, and only the main branch or a release tag (the deploy runs on a v* tag).
    # PR trust intentionally omitted: a pull request must never be able to deploy. Use a separate
    # read-only role if PR plan previews are ever needed.
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values = [
        "${local.sub_prefix}:ref:refs/heads/main",
        "${local.sub_prefix}:ref:refs/tags/v*",
      ]
    }
  }
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github_actions" {
  name               = "edgarqa-github-actions"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

# --- what the deploy workflow may do (M9 3.4) -----------------------------------------------------
# Build the image, push it, hand the release bundle to the box and have the box deploy it. Nothing
# here can read data, create infrastructure or touch IAM.

data "aws_iam_policy_document" "deploy" {
  # `docker login` to ECR: a registry-wide token; the action has no resource scope.
  statement {
    sid       = "EcrLogin"
    effect    = "Allow"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  # Push the API image, to its own repository only. Tags are immutable git SHAs.
  statement {
    sid    = "PushApiImage"
    effect = "Allow"
    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:InitiateLayerUpload",
      "ecr:UploadLayerPart",
      "ecr:CompleteLayerUpload",
      "ecr:PutImage",
      "ecr:BatchGetImage",
      "ecr:GetDownloadUrlForLayer",
    ]
    resources = [var.ecr_repository_arn]
  }

  # The release bundle (compose file, deploy.sh, the migration) the box downloads: one prefix.
  statement {
    sid       = "UploadReleaseBundle"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${var.lake_bucket_arn}/artifacts/serving/releases/*"]
  }

  # Run a shell command on the serving box, and only on it (matched by its Name tag), using the
  # stock AWS-RunShellScript document.
  statement {
    sid       = "RunDeployOnTheBox"
    effect    = "Allow"
    actions   = ["ssm:SendCommand"]
    resources = ["arn:aws:ec2:${var.region}:${var.account_id}:instance/*"]
    condition {
      test     = "StringEquals"
      variable = "ssm:resourceTag/Name"
      values   = ["edgarqa-serving-box"]
    }
  }

  statement {
    sid       = "UseShellDocument"
    effect    = "Allow"
    actions   = ["ssm:SendCommand"]
    resources = ["arn:aws:ssm:${var.region}::document/AWS-RunShellScript"]
  }

  # Read the result of the command it sent. Neither action supports resource scoping.
  statement {
    sid       = "ReadCommandResult"
    effect    = "Allow"
    actions   = ["ssm:GetCommandInvocation", "ssm:ListCommandInvocations"]
    resources = ["*"]
  }

  # Find the box's instance id by tag (DescribeInstances has no resource scope).
  statement {
    sid       = "FindTheBox"
    effect    = "Allow"
    actions   = ["ec2:DescribeInstances"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "edgarqa-deploy"
  role   = aws_iam_role.github_actions.id
  policy = data.aws_iam_policy_document.deploy.json
}
