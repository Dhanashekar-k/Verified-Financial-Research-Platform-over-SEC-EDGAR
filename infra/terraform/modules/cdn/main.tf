# One CloudFront distribution in front of the serving box (M9, ADR-072).
#
# The UI is one page served by the API itself, so there is a single origin: the box (HTTP, port 80,
# its Elastic IP's public DNS name). Two things keep the box from being reached any other way:
# its security group admits only CloudFront's origin-facing prefix list (modules/serving_db), and
# every origin request carries the secret header X-Origin-Verify that the API checks.
#
# A CloudFront VPC origin would avoid the public address altogether, but needs the box in a private
# subnet and a way for it to reach SSM and ECR without a NAT gateway (VPC endpoints cost money
# every hour); the prefix list plus the secret header is the manual's fallback and is what is used.
# CloudFront to the box is plain HTTP on the public internet: the viewer's connection is HTTPS,
# the origin leg is not. Nothing secret crosses it except the invite key in the Authorization header.

locals {
  # AWS managed policies (stable, documented ids).
  caching_disabled        = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" # Managed-CachingDisabled
  all_viewer_except_host  = "b689b0a8-53d0-40ab-baf2-68738e2966ac" # Managed-AllViewerExceptHostHeader (forwards Authorization)
  security_headers_policy = "67f7725c-6f97-4210-82d7-5512b31e9d03" # Managed-SecurityHeadersPolicy
  origin_id               = "edgarqa-serving-box"
}

# Static files (the UI's scripts and styles): cached briefly, so a deploy shows up within minutes.
resource "aws_cloudfront_cache_policy" "static" {
  name        = "edgarqa-static-short"
  comment     = "UI assets: 5 minutes by default, never more than an hour"
  default_ttl = 300
  min_ttl     = 0
  max_ttl     = 3600

  parameters_in_cache_key_and_forwarded_to_origin {
    enable_accept_encoding_gzip   = true
    enable_accept_encoding_brotli = true
    cookies_config {
      cookie_behavior = "none"
    }
    headers_config {
      header_behavior = "none"
    }
    query_strings_config {
      query_string_behavior = "none"
    }
  }
}

resource "aws_cloudfront_distribution" "this" {
  enabled         = true
  comment         = "edgarqa: UI and API in front of the serving box"
  http_version    = "http2and3"
  is_ipv6_enabled = true
  price_class     = "PriceClass_100" # North America and Europe edges: the cheapest class

  origin {
    origin_id   = local.origin_id
    domain_name = var.origin_domain

    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "http-only"
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 60 # the default limit; an answer takes seconds, a follower waits up to 20
      origin_keepalive_timeout = 5
    }

    custom_header {
      name  = "X-Origin-Verify"
      value = var.origin_verify_secret
    }
  }

  # Everything dynamic (the page, /v1/*): never cached by CloudFront (the API has its own cache),
  # every viewer header forwarded, including Authorization (forgetting it makes every call a 401).
  default_cache_behavior {
    target_origin_id           = local.origin_id
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = local.caching_disabled
    origin_request_policy_id   = local.all_viewer_except_host
    response_headers_policy_id = local.security_headers_policy
  }

  ordered_cache_behavior {
    path_pattern               = "/static/*"
    target_origin_id           = local.origin_id
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = aws_cloudfront_cache_policy.static.id
    response_headers_policy_id = local.security_headers_policy
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true # https://<id>.cloudfront.net; a custom domain comes later
  }
}

# The API's CORS origin (the UI is same-origin, so this only locks other sites out).
resource "aws_ssm_parameter" "cors_origin" {
  name        = "${var.ssm_prefix}/cors_origin"
  description = "The CloudFront URL; the API allows this origin and no other."
  type        = "String"
  value       = "https://${aws_cloudfront_distribution.this.domain_name}"
}
