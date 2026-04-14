terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# =====================================================
# DynamoDB Table for URL Shortening
# =====================================================
resource "aws_dynamodb_table" "url_mappings" {
  name         = "${var.environment}-${var.project_name}-url-mappings"
  billing_mode = "PAY_PER_REQUEST" # On-demand pricing
  hash_key     = "short_code"

  attribute {
    name = "short_code"
    type = "S" # String
  }

  # Optional: Add TTL for automatic cleanup of old URLs
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  # Optional: Add GSI for querying by document_number
  global_secondary_index {
    name            = "document-number-index"
    hash_key        = "document_number"
    projection_type = "ALL"
  }

  attribute {
    name = "document_number"
    type = "S"
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-url-mappings"
  }
}
