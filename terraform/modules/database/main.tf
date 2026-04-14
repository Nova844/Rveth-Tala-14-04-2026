terraform {
  required_providers {
    # This module declares it needs 'random', but doesn't care which version.
    # The root module will provide a configured instance of it.
    random = {
      source = "hashicorp/random"
    }
    aws = {
      source = "hashicorp/aws"
    }
  }
}

locals {
  # Use consistent naming with underscores for PostgreSQL
  dbname = "${var.environment}_${replace(var.project_name, "-", "_")}_db"

  # Ensure it doesn't exceed PostgreSQL's 63 character limit
  dbname_truncated = substr(local.dbname, 0, 63)
}

# =====================================================
# Secrets Manager for RDS Credentials
# =====================================================
resource "random_password" "db_password" {
  length           = 16
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

resource "aws_secretsmanager_secret" "db_credentials" {
  name                    = "${var.environment}-${var.project_name}-database-credentials"
  description             = "Credentials for the RDS database"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "db_credentials" {
  secret_id = aws_secretsmanager_secret.db_credentials.id
  secret_string = jsonencode({
    username = "adminuser"
    password = random_password.db_password.result
    engine   = "postgres"
    host     = aws_db_instance.main.address
    port     = aws_db_instance.main.port
    dbname   = local.dbname_truncated
  })
}

resource "aws_db_instance" "main" {
  identifier        = "${var.environment}-${var.project_name}-db"
  engine            = "postgres"
  engine_version    = "14.17"
  instance_class    = var.db_instance_class
  allocated_storage = var.db_allocated_storage

  db_name  = local.dbname_truncated
  username = "adminuser"
  password = random_password.db_password.result

  db_subnet_group_name   = var.db_subnet_group_name
  vpc_security_group_ids = [var.database_security_group_id]

  multi_az                  = var.db_multi_az
  backup_retention_period   = var.db_backup_retention_days
  deletion_protection       = var.db_deletion_protection
  skip_final_snapshot       = var.environment == "prod" ? false : true
  final_snapshot_identifier = var.environment == "prod" ? "${var.environment}-${var.project_name}-final-snapshot-${formatdate("YYYY-MM-DD-hhmm", timestamp())}" : null

  tags = {
    Name = "${var.environment}-${var.project_name}-db"
  }
}

# =====================================================
# DynamoDB Tables
# =====================================================
resource "aws_dynamodb_table" "sessions" {
  name         = "${var.environment}-${var.project_name}-user-sessions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "SessionId"

  attribute {
    name = "SessionId"
    type = "S"
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-sessions-table"
  }
}

resource "aws_dynamodb_table" "preferences" {
  name         = "${var.environment}-${var.project_name}-user-preferences"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "UserId"

  attribute {
    name = "UserId"
    type = "S"
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-preferences-table"
  }
}

# =====================================================
# RDS Proxy for Connection Pooling
# =====================================================
resource "aws_db_proxy" "main" {
  name          = "${var.environment}-${var.project_name}-proxy"
  engine_family = "POSTGRESQL"
  auth {
    auth_scheme = "SECRETS"
    secret_arn  = aws_secretsmanager_secret.db_credentials.arn
  }

  role_arn               = aws_iam_role.proxy_role.arn
  vpc_subnet_ids         = var.database_subnet_ids
  vpc_security_group_ids = [var.database_security_group_id]

  require_tls         = true
  idle_client_timeout = 1800

  depends_on = [
    aws_iam_role_policy.proxy_policy
  ]
}

# RDS Proxy Target Group - Configures connection pooling
resource "aws_db_proxy_default_target_group" "main" {
  db_proxy_name = aws_db_proxy.main.name

  connection_pool_config {
    max_connections_percent      = 100
    max_idle_connections_percent = 50
    connection_borrow_timeout    = 120
  }
}

# RDS Proxy Target - Associates the proxy with the RDS instance
resource "aws_db_proxy_target" "main" {
  db_proxy_name          = aws_db_proxy.main.name
  target_group_name      = aws_db_proxy_default_target_group.main.name
  db_instance_identifier = aws_db_instance.main.identifier
}

resource "aws_iam_role" "proxy_role" {
  name = "${var.environment}-${var.project_name}-rds-proxy-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "rds.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "proxy_policy" {
  name = "${var.environment}-${var.project_name}-rds-proxy-policy"
  role = aws_iam_role.proxy_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret"
      ]
      Resource = aws_secretsmanager_secret.db_credentials.arn
    }]
  })
}