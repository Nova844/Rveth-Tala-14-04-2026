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
resource "aws_iam_role" "twilio_handler_role" {
  name               = "${var.environment}-${var.project_name}-twilio-handler-role"
  assume_role_policy = var.twilio_trust_policy_json
}

resource "aws_iam_policy" "twilio_handler_policy" {
  name   = "${var.environment}-${var.project_name}-twilio-handler-policy"
  policy = var.twilio_permissions_json
}

resource "aws_iam_role_policy_attachment" "twilio_handler" {
  role       = aws_iam_role.twilio_handler_role.name
  policy_arn = aws_iam_policy.twilio_handler_policy.arn
}

resource "aws_iam_role_policy_attachment" "vpc_access" {
  role       = aws_iam_role.twilio_handler_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# =====================================================
# Package Lambda Code
# =====================================================
data "archive_file" "whatsapp_webhook_handler" {
  type        = "zip"
  source_dir  = "${path.root}/../build/lambda/whatsapp_webhook_handler"
  output_path = "${path.root}/../archive/whatsapp_webhook_handler.zip"
}

# =====================================================
# Lambda Function Resources
# =====================================================
resource "aws_lambda_function" "whatsapp_webhook_handler" {
  function_name = "${var.environment}-${var.project_name}-whatsapp-webhook-handler"
  role          = aws_iam_role.twilio_handler_role.arn
  handler       = "app.lambda_handler"
  runtime       = var.lambda_runtime
  timeout       = var.lambda_timeout
  memory_size   = var.lambda_memory_size

  filename         = data.archive_file.whatsapp_webhook_handler.output_path
  source_code_hash = data.archive_file.whatsapp_webhook_handler.output_base64sha256

  layers = [var.common_layer_arn]

  vpc_config {
    subnet_ids         = var.lambda_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      SESSIONS_TABLE_NAME        = var.sessions_table_name
      CONFIRMATION_SESSION_TABLE = var.confirmation_table_name
      BEDROCK_AGENT_ID           = var.bedrock_agent_id
      BEDROCK_AGENT_ALIAS_ID     = var.bedrock_agent_alias_id
      DB_SECRET_ARN              = var.db_secret_arn
      WHATSAPP_PHONE_NUMBER_ID   = var.whatsapp_number_id
      WHATSAPP_VERIFY_TOKEN      = var.whatsapp_verification_token
      WHATSAPP_ACCESS_TOKEN      = var.whatsapp_access_token
      CONVERSATION_HISTORY_TABLE = var.conversation_history_table_name
    }
  }
}

# =====================================================
# API Gateway Integration and Route
# =====================================================
resource "aws_apigatewayv2_integration" "whatsapp_webhook" {
  api_id           = var.api_gateway_id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.whatsapp_webhook_handler.invoke_arn
}

resource "aws_apigatewayv2_route" "whatsapp_webhook" {
  api_id    = var.api_gateway_id
  route_key = "POST /webhook"
  target    = "integrations/${aws_apigatewayv2_integration.whatsapp_webhook.id}"
}

resource "aws_apigatewayv2_route" "whatsapp_webhook_get" {
  api_id    = var.api_gateway_id
  route_key = "GET /webhook"
  target    = "integrations/${aws_apigatewayv2_integration.whatsapp_webhook.id}"
}

# =====================================================
# Lambda Permissions
# =====================================================
resource "aws_lambda_permission" "api_gateway_invoke_twilio" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.whatsapp_webhook_handler.function_name
  principal     = "apigateway.amazonaws.com"

  source_arn = "${var.api_gateway_execution_arn}/${var.api_gateway_stage_name}/POST/webhook"
}

# Allow API Gateway to invoke the Twilio webhook Lambda (GET)
resource "aws_lambda_permission" "api_gateway_invoke_twilio_get" {
  statement_id  = "AllowAPIGatewayInvokeGet"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.whatsapp_webhook_handler.function_name
  principal     = "apigateway.amazonaws.com"

  source_arn = "${var.api_gateway_execution_arn}/${var.api_gateway_stage_name}/GET/webhook"
}
# =====================================================
# Permission to write to Conversation History
# =====================================================
resource "aws_iam_role_policy" "conversation_history_access" {
  name = "${var.environment}-${var.project_name}-webhook-conversation-history-access"
  role = aws_iam_role.twilio_handler_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = [
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:GetItem" # useful for robust logging if we want to check previous state
        ]
        Effect   = "Allow"
        Resource = var.conversation_history_table_arn
      }
    ]
  })
}
