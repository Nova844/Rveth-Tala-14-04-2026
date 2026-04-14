terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# =====================================================
# DynamoDB Table for Confirmation Session Storage
# =====================================================

resource "aws_dynamodb_table" "confirmation_sessions" {
  name         = "${var.environment}-${var.project_name}-confirmation-sessions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"

  attribute {
    name = "session_id"
    type = "S"
  }

  # TTL for automatic cleanup of expired sessions
  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  # Enable point-in-time recovery for production
  point_in_time_recovery {
    enabled = var.enable_pitr
  }

  # Server-side encryption
  server_side_encryption {
    enabled = true
  }

  tags = {
    Name        = "${var.environment}-${var.project_name}-confirmation-sessions"
    Environment = var.environment
    ManagedBy   = "Terraform"
    Purpose     = "Store pending confirmation data for Bedrock Agent"
  }
}

# =====================================================
# IAM Policy for DynamoDB Access
# =====================================================

# Policy document for Lambda functions to access the table
data "aws_iam_policy_document" "dynamodb_access" {
  statement {
    sid    = "AllowDynamoDBAccess"
    effect = "Allow"

    actions = [
      "dynamodb:PutItem",
      "dynamodb:GetItem",
      "dynamodb:UpdateItem",
      "dynamodb:DeleteItem",
      "dynamodb:Query"
    ]

    resources = [
      aws_dynamodb_table.confirmation_sessions.arn
    ]
  }
}

resource "aws_iam_policy" "dynamodb_access" {
  name        = "${var.environment}-${var.project_name}-confirmation-sessions-access"
  description = "Allows Lambda functions to access confirmation sessions DynamoDB table"
  policy      = data.aws_iam_policy_document.dynamodb_access.json
}
