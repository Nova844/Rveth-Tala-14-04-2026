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
# Package Lambda Code
# =====================================================
data "archive_file" "url_shortener" {
  type        = "zip"
  source_dir  = "${path.root}/../build/lambda/url_shortener"
  output_path = "${path.root}/../archive/url_shortener.zip"
}

# =====================================================
# IAM Role for URL Shortener Lambda
# =====================================================
resource "aws_iam_role" "url_shortener_role" {
  name               = "${var.environment}-${var.project_name}-url-shortener-role"
  assume_role_policy = var.lambda_trust_policy_json
}

resource "aws_iam_policy" "url_shortener_policy" {
  name   = "${var.environment}-${var.project_name}-url-shortener-policy"
  policy = var.lambda_permissions_json
}

resource "aws_iam_role_policy_attachment" "url_shortener" {
  role       = aws_iam_role.url_shortener_role.name
  policy_arn = aws_iam_policy.url_shortener_policy.arn
}

# =====================================================
# Lambda Function
# =====================================================
resource "aws_lambda_function" "url_shortener" {
  function_name = "${var.environment}-${var.project_name}-url-shortener"
  role          = aws_iam_role.url_shortener_role.arn
  handler       = "app.lambda_handler"
  runtime       = var.lambda_runtime
  timeout       = 10  # Short timeout for redirects
  memory_size   = 256 # Minimal memory needed

  filename         = data.archive_file.url_shortener.output_path
  source_code_hash = data.archive_file.url_shortener.output_base64sha256

  environment {
    variables = {
      URL_MAPPINGS_TABLE_NAME = var.url_mappings_table_name
      DOCUMENTS_BUCKET_NAME   = var.documents_bucket_name
    }
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-url-shortener"
  }
}

# =====================================================
# API Gateway HTTP API
# =====================================================
resource "aws_apigatewayv2_api" "url_shortener" {
  name          = "${var.environment}-${var.project_name}-url-shortener-api"
  protocol_type = "HTTP"
  description   = "URL shortener redirect API"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET"]
    allow_headers = ["*"]
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-url-shortener-api"
  }
}

# =====================================================
# API Gateway Stage
# =====================================================
resource "aws_apigatewayv2_stage" "url_shortener" {
  api_id      = aws_apigatewayv2_api.url_shortener.id
  name        = "$default"
  auto_deploy = true

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_gateway_logs.arn
    format = jsonencode({
      requestId      = "$context.requestId"
      ip             = "$context.identity.sourceIp"
      requestTime    = "$context.requestTime"
      httpMethod     = "$context.httpMethod"
      routeKey       = "$context.routeKey"
      status         = "$context.status"
      protocol       = "$context.protocol"
      responseLength = "$context.responseLength"
    })
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-url-shortener-stage"
  }
}

# =====================================================
# CloudWatch Log Group for API Gateway
# =====================================================
resource "aws_cloudwatch_log_group" "api_gateway_logs" {
  name              = "/aws/apigateway/${var.environment}-${var.project_name}-url-shortener"
  retention_in_days = 7

  tags = {
    Name = "${var.environment}-${var.project_name}-url-shortener-logs"
  }
}

# =====================================================
# API Gateway Integration with Lambda
# =====================================================
resource "aws_apigatewayv2_integration" "url_shortener" {
  api_id           = aws_apigatewayv2_api.url_shortener.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.url_shortener.invoke_arn

  payload_format_version = "2.0"
}

# =====================================================
# API Gateway Route
# =====================================================
resource "aws_apigatewayv2_route" "url_shortener" {
  api_id    = aws_apigatewayv2_api.url_shortener.id
  route_key = "GET /{short_code}"
  target    = "integrations/${aws_apigatewayv2_integration.url_shortener.id}"
}

# =====================================================
# Lambda Permission for API Gateway
# =====================================================
resource "aws_lambda_permission" "api_gateway_invoke" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.url_shortener.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.url_shortener.execution_arn}/*/*"
}
