# =====================================================
# API Gateway (HTTP API)
# =====================================================
resource "aws_apigatewayv2_api" "main" {
  name          = "${var.environment}-${var.project_name}-api"
  protocol_type = "HTTP"
  description   = "API for the ${var.project_name} application"

  # Define CORS configuration to allow web browsers to call the API
  cors_configuration {
    allow_origins = ["*"] # For production, restrict this to your actual domain
    allow_methods = ["*"] # Can be restricted to POST, GET, etc.
    allow_headers = ["*"] # Can be restricted to specific headers
    max_age       = 300
  }
}

# =====================================================
# CloudWatch Log Group for Access Logs
# =====================================================
resource "aws_cloudwatch_log_group" "api_logs" {
  count             = var.enable_logging ? 1 : 0
  name              = "/aws/apigateway/${aws_apigatewayv2_api.main.name}"
  retention_in_days = 14
}

# =====================================================
# API Gateway Stage (Deployment Environment)
# =====================================================
resource "aws_apigatewayv2_stage" "main" {
  api_id = aws_apigatewayv2_api.main.id
  name   = var.stage_name

  auto_deploy = true

  # Configure throttling settings for this stage
  default_route_settings {
    throttling_burst_limit = var.throttle_burst_limit
    throttling_rate_limit  = var.throttle_rate_limit
  }

  # Configure tracing and logging for this stage
  dynamic "access_log_settings" {
    for_each = var.enable_logging ? [1] : []
    content {
      destination_arn = aws_cloudwatch_log_group.api_logs[0].arn
      # A standard JSON format for detailed logging
      format = jsonencode({
        requestId               = "$context.requestId"
        sourceIp                = "$context.identity.sourceIp"
        requestTime             = "$context.requestTime"
        protocol                = "$context.protocol"
        httpMethod              = "$context.httpMethod"
        resourcePath            = "$context.resourcePath"
        status                  = "$context.status"
        responseLength          = "$context.responseLength"
        integrationErrorMessage = "$context.integrationErrorMessage"
      })
    }
  }
}

# AWS X-Ray tracing is enabled on the stage via the AWS provider settings,
# but we can explicitly link the API to X-Ray here for clarity if needed.
# However, the stage-level configuration above is often sufficient.