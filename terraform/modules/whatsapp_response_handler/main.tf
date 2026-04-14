terraform {
  required_providers {
    archive = {
      source = "hashicorp/archive"
    }
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# =====================================================
# IAM Role for Lambda
# =====================================================
resource "aws_iam_role" "lambda_exec_role" {
  name = "${var.environment}-${var.project_name}-whatsapp-response-handler-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })
}

# Add VPC execution permissions
resource "aws_iam_role_policy_attachment" "vpc_access" {
  role       = aws_iam_role.lambda_exec_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_iam_role_policy" "conversation_history_access" {
  name = "${var.environment}-${var.project_name}-responder-conversation-history-access"
  role = aws_iam_role.lambda_exec_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = [
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:GetItem"
        ]
        Effect   = "Allow"
        Resource = var.conversation_history_table_arn
      }
    ]
  })
}

# =====================================================
# Package Lambda Code
# =====================================================
data "archive_file" "whatsapp_response_handler" {
  type        = "zip"
  source_dir  = "${path.root}/../build/lambda/whatsapp_response_handler"
  output_path = "${path.root}/../archive/whatsapp_response_handler.zip"
}

# =====================================================
# Lambda Function
# =====================================================
resource "aws_lambda_function" "whatsapp_response_handler" {
  function_name = "${var.environment}-${var.project_name}-whatsapp-response-handler"
  role          = aws_iam_role.lambda_exec_role.arn
  handler       = "app.lambda_handler"
  runtime       = var.lambda_runtime
  timeout       = 60
  memory_size   = 512

  filename         = data.archive_file.whatsapp_response_handler.output_path
  source_code_hash = data.archive_file.whatsapp_response_handler.output_base64sha256

  # Add common layer for rvlib access
  layers = [var.common_layer_arn]

  # Add VPC configuration to access RDS
  vpc_config {
    subnet_ids         = var.lambda_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      WHATSAPP_PHONE_NUMBER_ID   = var.whatsapp_number_id
      WHATSAPP_VERIFY_TOKEN      = var.whatsapp_verification_token
      WHATSAPP_ACCESS_TOKEN      = var.whatsapp_access_token
      CONVERSATION_HISTORY_TABLE = var.conversation_history_table_name
    }
  }
}
