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
  name = "${var.environment}-${var.project_name}-invoice-proxy-role"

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

resource "aws_iam_role_policy" "lambda_permissions" {
  name = "${var.environment}-${var.project_name}-invoice-proxy-policy"
  role = aws_iam_role.lambda_exec_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "lambda:InvokeFunction"
        ]
        Resource = [
          var.responder_lambda_arn,
          "${var.responder_lambda_arn}:*",
          aws_lambda_function.invoice_proxy.arn,
          "${aws_lambda_function.invoice_proxy.arn}:*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:*:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject"
        ]
        Resource = "${var.documents_bucket_arn}/*"
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]
        Resource = var.db_secret_arn
      },
      {
        Effect = "Allow"
        Action = [
          "rds:DescribeDBProxies"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem"
        ]
        Resource = var.url_mappings_table_arn
      }
    ]
  })
}

# Add VPC execution permissions
resource "aws_iam_role_policy_attachment" "vpc_access" {
  role       = aws_iam_role.lambda_exec_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# =====================================================
# Package Lambda Code
# =====================================================
data "archive_file" "invoice_proxy" {
  type        = "zip"
  source_dir  = "${path.root}/../build/lambda/invoice_proxy"
  output_path = "${path.root}/../archive/invoice_proxy.zip"
}

# =====================================================
# Lambda Function
# =====================================================
resource "aws_lambda_function" "invoice_proxy" {
  function_name = "${var.environment}-${var.project_name}-invoice-proxy"
  role          = aws_iam_role.lambda_exec_role.arn
  handler       = "app.lambda_handler"
  runtime       = var.lambda_runtime
  timeout       = 60
  memory_size   = 512

  filename         = data.archive_file.invoice_proxy.output_path
  source_code_hash = data.archive_file.invoice_proxy.output_base64sha256

  # Add common layer for rvlib access
  layers = [var.common_layer_arn]

  # Add VPC configuration to access RDS
  vpc_config {
    subnet_ids         = var.lambda_subnet_ids
    security_group_ids = [var.lambda_security_group_id]
  }

  environment {
    variables = {
      INVOICE_SERVICE_URL        = var.invoice_service_url
      DOCUMENTS_BUCKET_NAME      = var.documents_bucket_name
      DB_SECRET_ARN              = var.db_secret_arn
      DB_PROXY_ENDPOINT          = var.db_proxy_endpoint
      URL_MAPPINGS_TABLE_NAME    = var.url_mappings_table_name
      URL_SHORTENER_API_ENDPOINT = var.url_shortener_api_endpoint
      RESPONSE_HANDLER_LAMBDA_NAME = var.response_handler_lambda_name
    }
  }
}