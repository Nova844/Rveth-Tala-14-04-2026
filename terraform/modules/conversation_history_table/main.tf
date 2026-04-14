
resource "aws_dynamodb_table" "conversation_history" {
  name         = "${var.environment}-${var.project_name}-conversation-history"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "SessionId"
  range_key    = "Timestamp"

  attribute {
    name = "SessionId"
    type = "S"
  }

  attribute {
    name = "Timestamp"
    type = "S"
  }

  ttl {
    attribute_name = "ExpiresAt"
    enabled        = true
  }

  tags = {
    Name        = "${var.environment}-${var.project_name}-conversation-history"
    Environment = var.environment
    Project     = var.project_name
  }
}
