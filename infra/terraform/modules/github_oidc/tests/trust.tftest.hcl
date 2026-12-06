# Which GitHub tokens may assume the deploy role, run with
# `terraform -chdir=infra/terraform/modules/github_oidc test` (no credentials: the provider is
# mocked). Found in Sprint C part 2a: a repository using GitHub's immutable subject claim sends
# `repo:<owner>@<id>/<name>@<id>:ref:...`, which the by-name pattern never matches.

mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
}

variables {
  github_repo        = "owner/name"
  account_id         = "123456789012"
  region             = "us-east-2"
  ecr_repository_arn = "arn:aws:ecr:us-east-2:123456789012:repository/x"
  lake_bucket_arn    = "arn:aws:s3:::lake-test"
}

run "by_default_the_repository_is_named_in_the_subject" {
  command = plan
  assert {
    condition = toset(flatten([
      for c in data.aws_iam_policy_document.trust.statement[0].condition : c.values
      if c.variable == "token.actions.githubusercontent.com:sub"
      ])) == toset([
      "repo:owner/name:ref:refs/heads/main",
      "repo:owner/name:ref:refs/tags/v*",
    ])
    error_message = "the default trust must be the main branch and v* tags of the named repository"
  }
}

run "an_immutable_subject_prefix_replaces_the_name_and_never_adds_to_it" {
  command = plan
  variables {
    oidc_subject_prefix = "repo:owner@1/name@2"
  }
  assert {
    condition = toset(flatten([
      for c in data.aws_iam_policy_document.trust.statement[0].condition : c.values
      if c.variable == "token.actions.githubusercontent.com:sub"
      ])) == toset([
      "repo:owner@1/name@2:ref:refs/heads/main",
      "repo:owner@1/name@2:ref:refs/tags/v*",
    ])
    error_message = "with a prefix set, only that prefix may assume the role (no by-name pattern)"
  }
}
