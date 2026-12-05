# The SEC rate arithmetic (Hard rule 9: at most 8 requests a second in total), run with
# `terraform -chdir=infra/terraform/modules/ingest test` (no credentials: the provider is mocked).

mock_provider "aws" {
  # The mock's random string is not a JSON object, which the IAM resources check.
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
}

variables {
  account_id       = "123456789012"
  region           = "us-east-2"
  lake_bucket_name = "lake-test"
  alert_email      = "ops@example.org"
  sec_user_agent   = "test test@example.org"
}

run "defaults_are_within_the_budget" {
  command = plan
}

run "with_an_image_tag_the_six_functions_and_the_mapping_are_planned" {
  command = plan
  variables {
    image_tag = "abc1234"
  }
  assert {
    condition     = length(aws_lambda_function.fn) == 6
    error_message = "expected discover, process_filing, drain, merge, companyfacts and probe"
  }
  assert {
    condition     = aws_lambda_event_source_mapping.filings[0].scaling_config[0].maximum_concurrency == 2 && aws_lambda_event_source_mapping.filings[0].batch_size == 1
    error_message = "the filings mapping must be batch 1, at most 2 concurrent"
  }
  assert {
    condition     = aws_lambda_function.fn["process_filing"].reserved_concurrent_executions == 2
    error_message = "process_filing reserved concurrency must be 2"
  }
}

run "two_workers_at_four_a_second_plus_the_probe_is_too_much" {
  command = plan
  variables {
    sec_requests = {
      workers_concurrency = 2
      workers_rate        = 4
      phase_rate          = 4
      probe_rate          = 0.5
    }
  }
  expect_failures = [var.sec_requests]
}

run "two_workers_at_three_and_a_half_a_second_fit" {
  command = plan
  variables {
    sec_requests = {
      workers_concurrency = 2
      workers_rate        = 3.5
      phase_rate          = 4
      probe_rate          = 1
    }
  }
}

run "a_worker_over_four_a_second_is_refused" {
  command = plan
  variables {
    sec_requests = {
      workers_concurrency = 1
      workers_rate        = 5
      phase_rate          = 4
      probe_rate          = 0.5
    }
  }
  expect_failures = [var.sec_requests]
}

run "four_workers_at_two_plus_the_probe_exceed_eight" {
  command = plan
  variables {
    sec_requests = {
      workers_concurrency = 4
      workers_rate        = 2
      phase_rate          = 4
      probe_rate          = 0.5
    }
  }
  expect_failures = [var.sec_requests]
}

run "the_phase_functions_alone_may_not_exceed_the_budget" {
  command = plan
  variables {
    sec_requests = {
      workers_concurrency = 1
      workers_rate        = 3
      phase_rate          = 8
      probe_rate          = 0.5
    }
  }
  expect_failures = [var.sec_requests]
}
