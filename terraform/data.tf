# =====================================================
# Data Sources and IAM Policy Documents
# File: data.tf
# =====================================================

# =====================================================
# AWS Account and Region Context
# =====================================================
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# =====================================================
# Bedrock Agent Trust Policy
# =====================================================
data "aws_iam_policy_document" "bedrock_agent_trust" {
  statement {
    sid     = "AllowBedrockServiceAssumeRole"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }

    condition {
      test     = "ArnLike"
      variable = "AWS:SourceArn"
      values   = ["arn:aws:bedrock:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:agent/*"]
    }
  }
}

# =====================================================
# Bedrock Agent Permissions (Direct JSON)
# =====================================================
locals {
  bedrock_agent_permissions_json = jsonencode(
    {
      "Version" : "2012-10-17",
      "Statement" : [
        {
          "Effect" : "Allow",
          "Action" : [
            "bedrock:InvokeModel*",
            "bedrock:CreateInferenceProfile",
            "bedrock:GetFoundationModel",
            "bedrock:ListFoundationModels"
          ],
          "Resource" : [
            "arn:aws:bedrock:*::foundation-model/*",
            "arn:aws:bedrock:*:*:inference-profile/*",
            "arn:aws:bedrock:*:*:application-inference-profile/*",
            "arn:aws:bedrock:eu-west-1:203010226071:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0"
          ]
        },
        {
          "Effect" : "Allow",
          "Action" : [
            "bedrock:GetInferenceProfile",
            "bedrock:ListInferenceProfiles",
            "bedrock:DeleteInferenceProfile",
            "bedrock:TagResource",
            "bedrock:UntagResource",
            "bedrock:ListTagsForResource"
          ],
          "Resource" : [
            "arn:aws:bedrock:*:*:inference-profile/*",
            "arn:aws:bedrock:*:*:application-inference-profile/*",
            "arn:aws:bedrock:eu-west-1:203010226071:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0"
          ]
        }
      ]
    }
  )
}

# =====================================================
# Lambda Action Group Trust Policy
# =====================================================
data "aws_iam_policy_document" "lambda_action_group_trust" {
  statement {
    sid     = "AllowLambdaServiceAssumeRole"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# =====================================================
# Lambda Action Group Permissions
# =====================================================
data "aws_iam_policy_document" "lambda_action_group_permissions" {
  # CloudWatch Logs
  statement {
    sid = "CloudWatchLogs"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]
    resources = [
      "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/${var.environment}-tala-*"
    ]
  }

  # RDS Access :Specific cluster only
  statement {
    sid = "RDSNetworkAccess"
    actions = [
      "rds:DescribeDBInstances",
      "rds:DescribeDBProxies"
    ]
    resources = ["*"]
  }

  # Read Database Secret
  statement {
    sid    = "AllowReadDatabaseSecret"
    effect = "Allow"
    actions = [
      "secretsmanager:GetSecretValue"
    ]
    # This dynamically gets the ARN of the secret created by the database module
    resources = [
      module.database.db_secret_arn
    ]
  }

  # Secrets Manager (for RDS credentials)
  statement {
    sid = "SecretsManagerAccess"
    actions = [
      "secretsmanager:GetSecretValue",
      "secretsmanager:DescribeSecret"
    ]
    resources = [
      "arn:aws:secretsmanager:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:secret:${var.environment}-tala-rds-credentials-*"
    ]
  }

  # DynamoDB Access
  statement {
    sid = "DynamoDBAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:DeleteItem",
      "dynamodb:Query",
      "dynamodb:Scan",
      "dynamodb:BatchGetItem",
      "dynamodb:BatchWriteItem"
    ]
    resources = [
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-${var.project_name}-user-*"
    ]
  }

  # DynamoDB Indexes
  statement {
    sid = "DynamoDBIndexAccess"
    actions = [
      "dynamodb:Query",
      "dynamodb:Scan"
    ]
    resources = [
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-tala-*/index/*"
    ]
  }

  # VPC Access: Scoped with conditions
  statement {
    sid = "VPCNetworkInterfaceCreate"
    actions = [
      "ec2:CreateNetworkInterface"
    ]
    resources = [
      "arn:aws:ec2:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:network-interface/*"
    ]

    condition {
      test     = "StringEquals"
      variable = "ec2:Vpc"
      values   = [module.networking.vpc_arn]
    }

    condition {
      test     = "ForAnyValue:StringEquals"
      variable = "ec2:Subnet"
      values   = module.networking.lambda_subnet_ids
    }

    condition {
      test     = "StringEquals"
      variable = "ec2:SecurityGroup"
      values   = [module.networking.lambda_security_group_id]
    }
  }

  statement {
    sid = "VPCNetworkInterfaceManage"
    actions = [
      "ec2:DescribeNetworkInterfaces",
      "ec2:DeleteNetworkInterface",
      "ec2:AssignPrivateIpAddresses",
      "ec2:UnassignPrivateIpAddresses"
    ]
    resources = ["*"]

    condition {
      test     = "StringEquals"
      variable = "ec2:Vpc"
      values   = [module.networking.vpc_arn]
    }
  }

  # Additional required VPC permissions for Lambda
  statement {
    sid = "VPCDescribeForLambda"
    actions = [
      "ec2:DescribeSubnets",
      "ec2:DescribeSecurityGroups",
      "ec2:DescribeVpcs"
    ]
    resources = ["*"]
  }

  # S3 Access for Logo Upload
  statement {
    sid = "S3LogoAccess"
    actions = [
      "s3:PutObject",
      "s3:GetObject",
      "s3:DeleteObject"
    ]
    resources = [
      "arn:aws:s3:::${var.environment}-${var.project_name}-documents/logos/*"
    ]
  }

  statement {
    sid = "S3BucketList"
    actions = [
      "s3:ListBucket"
    ]
    resources = [
      "arn:aws:s3:::${var.environment}-${var.project_name}-documents"
    ]
  }

  # X-Ray Tracing
  statement {
    sid = "XRayTracing"
    actions = [
      "xray:PutTraceSegments",
      "xray:PutTelemetryRecords"
    ]
    resources = ["*"]
  }
}

# =====================================================
# Twilio Webhook Lambda Trust Policy
# =====================================================
data "aws_iam_policy_document" "twilio_lambda_trust" {
  statement {
    sid     = "AllowLambdaServiceAssumeRole"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# =====================================================
# Twilio Webhook Lambda Permissions
# =====================================================
data "aws_iam_policy_document" "twilio_lambda_permissions" {
  # CloudWatch Logs
  statement {
    sid = "CloudWatchLogs"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]
    resources = [
      "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/${var.environment}-tala-twilio-webhook"
    ]
  }

  # Invoke Bedrock Agent
  statement {
    sid = "InvokeBedrockAgent"
    actions = [
      "bedrock:InvokeAgent"
    ]
    resources = [
      "arn:aws:bedrock:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:agent/*",
      "arn:aws:bedrock:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:agent-alias/*/*"
    ]
  }

  # Read Database Secret
  statement {
    sid    = "AllowReadDatabaseSecret"
    effect = "Allow"
    actions = [
      "secretsmanager:GetSecretValue"
    ]
    # This dynamically gets the ARN of the secret created by the database module
    resources = [
      module.database.db_secret_arn
    ]
  }

  # Invoke Lambda Functions
  statement {
    sid = "InvokeLambdaFunctions"
    actions = [
      "lambda:InvokeFunction",
      "lambda:InvokeAsync"
    ]
    resources = [
      "arn:aws:lambda:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:function:${var.environment}-tala-*"
    ]
  }

  # DynamoDB Sessions
  statement {
    sid = "DynamoDBSessionAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:DeleteItem",
      "dynamodb:Query"
    ]
    resources = [
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-tala-user-sessions",
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-tala-user-sessions/index/*"
    ]
  }

  # DynamoDB Confirmation Sessions (for Bedrock return control)
  statement {
    sid = "DynamoDBConfirmationSessionAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:DeleteItem"
    ]
    resources = [
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-${var.project_name}-confirmation-sessions"
    ]
  }

  # Parameter Store
  statement {
    sid = "ParameterStoreAccess"
    actions = [
      "ssm:GetParameter",
      "ssm:GetParameters",
      "ssm:GetParametersByPath"
    ]
    resources = [
      "arn:aws:ssm:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:parameter/${var.environment}/tala/*"
    ]
  }
}

# =====================================================
# API Gateway CloudWatch Trust Policy
# =====================================================
data "aws_iam_policy_document" "api_gateway_cloudwatch_trust" {
  statement {
    sid     = "AllowAPIGatewayAssumeRole"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["apigateway.amazonaws.com"]
    }
  }
}

# =====================================================
# Document Processing Lambda Permissions
# =====================================================
data "aws_iam_policy_document" "document_processing_permissions" {
  # S3 Access for Documents
  statement {
    sid = "S3DocumentAccess"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject"
    ]
    resources = [
      "arn:aws:s3:::${var.environment}-tala-documents/*"
    ]
  }

  statement {
    sid = "S3BucketList"
    actions = [
      "s3:ListBucket"
    ]
    resources = [
      "arn:aws:s3:::${var.environment}-tala-documents"
    ]
  }

  # Textract
  statement {
    sid = "TextractAccess"
    actions = [
      "textract:StartDocumentTextDetection",
      "textract:StartDocumentAnalysis",
      "textract:GetDocumentTextDetection",
      "textract:GetDocumentAnalysis",
      "textract:AnalyzeDocument",
      "textract:DetectDocumentText"
    ]
    resources = ["*"] # Textract doesn't support resource-level permissions
  }

  # Comprehend
  statement {
    sid = "ComprehendAccess"
    actions = [
      "comprehend:DetectEntities",
      "comprehend:DetectKeyPhrases",
      "comprehend:DetectSentiment",
      "comprehend:DetectSyntax"
    ]
    resources = ["*"] # Comprehend doesn't support resource-level permissions
  }
}

# =====================================================
# URL Shortener Lambda Trust Policy
# =====================================================
data "aws_iam_policy_document" "url_shortener_trust" {
  statement {
    sid     = "AllowLambdaServiceAssumeRole"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# =====================================================
# URL Shortener Lambda Permissions
# =====================================================
data "aws_iam_policy_document" "url_shortener_permissions" {
  # CloudWatch Logs
  statement {
    sid = "CloudWatchLogs"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]
    resources = [
      "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/${var.environment}-${var.project_name}-url-shortener:*"
    ]
  }

  # DynamoDB URL Mappings Table
  statement {
    sid = "DynamoDBURLMappingsAccess"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem"
    ]
    resources = [
      "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-${var.project_name}-url-mappings"
    ]
  }

  # S3 Documents Bucket (Read access to generate presigned URLs)
  statement {
    sid = "S3DocumentsRead"
    actions = [
      "s3:GetObject"
    ]
    resources = [
      "arn:aws:s3:::${var.environment}-${var.project_name}-documents/*"
    ]
  }
}
