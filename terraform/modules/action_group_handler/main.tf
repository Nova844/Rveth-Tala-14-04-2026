terraform {
  required_providers {
    # This module declares it needs 'archive', but doesn't care which version.
    # The root module will provide a configured instance of it.
    archive = {
      source = "hashicorp/archive"
    }
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# =====================================================
# IAM Role and Policy for Lambda Functions
# =====================================================
resource "aws_iam_role" "lambda_exec_role" {
  name               = "${var.environment}-${var.project_name}-lambda-exec-role"
  assume_role_policy = var.lambda_trust_policy_json
}

resource "aws_iam_policy" "lambda_permissions_policy" {
  name   = "${var.environment}-${var.project_name}-lambda-permissions-policy"
  policy = var.lambda_permissions_json
}

resource "aws_iam_role_policy_attachment" "lambda_permissions" {
  role       = aws_iam_role.lambda_exec_role.name
  policy_arn = aws_iam_policy.lambda_permissions_policy.arn
}

# This provides basic VPC permissions for the Lambda to create network interfaces.
resource "aws_iam_role_policy_attachment" "vpc_access" {
  role       = aws_iam_role.lambda_exec_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# =====================================================
# Package Lambda Code
# =====================================================
data "archive_file" "action_group_handler" {
  type        = "zip"
  source_dir  = "${path.root}/../build/lambda/action_group_handler" # Note the path!
  output_path = "${path.root}/../archive/action_group_handler.zip"
}

# =====================================================
# Lambda Function Resources
# =====================================================
resource "aws_lambda_function" "action_group_handler" {
  function_name = "${var.environment}-${var.project_name}-action-group-handler"
  role          = aws_iam_role.lambda_exec_role.arn
  handler       = "app.lambda_handler"
  runtime       = var.lambda_runtime
  timeout       = var.lambda_timeout
  memory_size   = var.lambda_memory_size

  filename         = data.archive_file.action_group_handler.output_path
  source_code_hash = data.archive_file.action_group_handler.output_base64sha256

  layers = [var.common_layer_arn]

  vpc_config {
    subnet_ids         = var.lambda_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      DB_SECRET_ARN          = var.db_secret_arn
      SESSIONS_TABLE_NAME    = var.sessions_table_name
      PREFERENCES_TABLE_NAME = var.preferences_table_name
      REGION                 = var.region
      DB_PROXY_ENDPOINT      = var.db_proxy_endpoint
      S3_BUCKET_NAME         = var.s3_bucket_name
      WHATSAPP_ACCESS_TOKEN  = var.whatsapp_access_token
    }
  }
}
