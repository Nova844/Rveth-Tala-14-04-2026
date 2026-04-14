terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# =====================================================
# ECR Repository for Invoice Service
# =====================================================
resource "aws_ecr_repository" "invoice_service" {
  name                 = "${var.environment}-tala-invoice"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-invoice-service"
  }
}

# =====================================================
# App Runner Auto Scaling Configuration
# =====================================================
resource "aws_apprunner_auto_scaling_configuration_version" "invoice_service" {
  auto_scaling_configuration_name = "${var.environment}-tala-invoice-scale"

  max_concurrency = 100
  max_size        = 5
  min_size        = 1

  tags = {
    Name = "${var.environment}-${var.project_name}-invoice-autoscaling"
  }
}

# =====================================================
# IAM Role for App Runner
# =====================================================
resource "aws_iam_role" "apprunner_service_role" {
  name = "${var.environment}-${var.project_name}-apprunner-service-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "build.apprunner.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "apprunner_ecr_access" {
  role       = aws_iam_role.apprunner_service_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

# =====================================================
# App Runner VPC Connector
# =====================================================
resource "aws_apprunner_vpc_connector" "connector" {
  vpc_connector_name = "${var.environment}-${var.project_name}-invoice-connector"
  subnets            = var.subnet_ids
  security_groups    = var.security_group_ids

  tags = {
    Name = "${var.environment}-${var.project_name}-invoice-connector"
  }
}

# =====================================================
# App Runner Service
# =====================================================
resource "aws_apprunner_service" "invoice_service" {
  service_name = "${var.environment}-tala-invoice-svc"

  source_configuration {
    authentication_configuration {
      access_role_arn = aws_iam_role.apprunner_service_role.arn
    }

    image_repository {
      image_identifier      = "${aws_ecr_repository.invoice_service.repository_url}:latest"
      image_repository_type = "ECR"

      image_configuration {
        port = "8080"

        runtime_environment_variables = {
          ENVIRONMENT  = var.environment
          DATABASE_URL = var.database_url
        }
      }
    }

    auto_deployments_enabled = true
  }

  network_configuration {
    egress_configuration {
      egress_type       = "VPC"
      vpc_connector_arn = aws_apprunner_vpc_connector.connector.arn
    }
  }

  instance_configuration {
    cpu    = "1024"
    memory = "2048"
  }

  auto_scaling_configuration_arn = aws_apprunner_auto_scaling_configuration_version.invoice_service.arn

  health_check_configuration {
    protocol            = "HTTP"
    path                = "/health"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 1
    unhealthy_threshold = 5
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-invoice-service"
  }
}
