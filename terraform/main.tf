# =====================================================
# Project Structure and Root main.tf
# =====================================================

# Project Directory Structure:
# terraform/
# ├── main.tf           (this file)
# ├── variables.tf      (root variables)
# ├── data.tf           (shared data sources)
# ├── outputs.tf        (root outputs)
# ├── terraform.tfvars  (environment-specific values)
# └── modules/
#     ├── networking/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     ├── database/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     ├── api_gateway/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     ├── lambda_functions/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     ├── documents_bucket/
#     │   ├── main.tf
#     │   └── outputs.tf
#     ├── invoice_proxy/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     ├── invoice_service/
#     │   ├── main.tf
#     │   ├── variables.tf
#     │   └── outputs.tf
#     └── bedrock_agent/
#         ├── main.tf
#         ├── variables.tf
#         └── outputs.tf

# =====================================================
# Root main.tf
# =====================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }

  # Backend configuration for remote state management in S3.
  # This is usually commented out for local development but should be enabled for
  # production and team collaboration.
  backend "s3" {
    bucket         = "tala-financial-terraform-state-cl7wvd4u"
    key            = "tala-financial/dev/terraform.tfstate"
    region         = "eu-west-1"
    dynamodb_table = "terraform-state-lock"
    encrypt        = true
  }
}

# ------------------------------------------------------------------------------
# AWS Provider Configuration
# ------------------------------------------------------------------------------
# Specifies the AWS provider and region. eu-west-1 (Ireland) is used.
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = merge(
      var.tags,
      {
        Environment = var.environment
        Terraform   = "true"
      }
    )
  }
}

# =====================================================
# Data Sources (from data.tf - defined at root level)
# =====================================================
# These are defined in data.tf but referenced here

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name

  # Construct common resource names
  name_prefix = "${var.environment}-${var.project_name}"

  agent_instructions = file("${path.root}/../src/bedrock_agent_assets/instructions.txt")

}

data "local_file" "user_management_api_schema" {
  filename = "${path.module}/../src/bedrock_agent_assets/openapi_schema_user_management.json"
}

data "local_file" "business_management_api_schema" {
  filename = "${path.module}/../src/bedrock_agent_assets/openapi_schema_business_management.json"
}

data "local_file" "transaction_management_api_schema" {
  filename = "${path.module}/../src/bedrock_agent_assets/openapi_schema_transaction_management.json"
}

data "local_file" "product_management_api_schema" {
  filename = "${path.module}/../src/bedrock_agent_assets/openapi_schema_product_management.json"
}

data "local_file" "documents_api_schema" {
  filename = "${path.module}/../src/bedrock_agent_assets/openapi_schema_documents.json"
}

# =====================================================
# Module: Shared Lambda Layer
# =====================================================

# 1. Package the shared code from the new 'layers' directory into a zip file.
data "archive_file" "common_layer_zip" {
  type = "zip"
  # This path is relative to the terraform directory
  source_dir  = "${path.module}/../build/layers/common"
  output_path = "${path.module}/../archive/common_layer.zip"
}

# 2. Create the Lambda Layer Version resource in AWS.
resource "aws_lambda_layer_version" "common_layer" {
  layer_name       = "${var.environment}-${var.project_name}-common-layer"
  filename         = data.archive_file.common_layer_zip.output_path
  source_code_hash = data.archive_file.common_layer_zip.output_base64sha256

  # Specify which runtimes this layer is compatible with
  compatible_runtimes = [var.lambda_runtime]
}

# =====================================================
# Module: Networking
# =====================================================
module "networking" {
  source = "./modules/networking"

  aws_region      = local.region
  aws_account_id  = local.account_id
  environment     = var.environment
  project_name    = var.project_name
  create_vpc      = var.create_vpc
  vpc_cidr        = var.vpc_cidr
  existing_vpc_id = var.existing_vpc_id

}

# =====================================================
# Module: Bastion Host
# =====================================================
module "bastion" {
  source = "./modules/bastion"
  count  = var.ssh_key_name != "" ? 1 : 0 # Only create if ssh_key_name is provided

  environment              = var.environment
  project_name             = var.project_name
  public_subnet_id         = module.networking.public_subnet_ids[0] # Use the first public subnet
  lambda_security_group_id = module.networking.lambda_security_group_id
}

# =====================================================
# Module: Database
# =====================================================
module "database" {
  source = "./modules/database"

  # --- Naming and AWS Context ---
  environment    = var.environment
  project_name   = var.project_name
  aws_region     = var.aws_region # Use the root variable for consistency
  aws_account_id = local.account_id

  # --- Networking Inputs (from the networking module) ---
  vpc_id                     = module.networking.vpc_id
  database_subnet_ids        = module.networking.database_subnet_ids
  database_security_group_id = module.networking.database_security_group_id
  db_subnet_group_name       = module.networking.db_subnet_group_name

  # --- RDS Configuration Inputs (from root variables) ---
  db_instance_class        = var.db_instance_class
  db_allocated_storage     = var.db_allocated_storage
  db_backup_retention_days = var.db_backup_retention_days
  db_multi_az              = var.db_multi_az
  db_deletion_protection   = var.db_deletion_protection
}

# =====================================================
# Module: Confirmation Sessions (DynamoDB)
# =====================================================
module "confirmation_sessions" {
  source = "./modules/confirmation_sessions"

  environment  = var.environment
  project_name = var.project_name
  enable_pitr  = var.environment == "prod" ? true : false
}

# =====================================================
# Module: API Gateway
# =====================================================
module "api_gateway" {
  source = "./modules/api_gateway"

  environment          = var.environment
  project_name         = var.project_name
  stage_name           = var.api_gateway_stage_name
  enable_logging       = var.enable_api_gateway_logging
  enable_xray_tracing  = var.enable_xray_tracing
  throttle_burst_limit = var.api_throttle_burst_limit
  throttle_rate_limit  = var.api_throttle_rate_limit

}

# =====================================================
# Module: Action Group Handler
# =====================================================
module "action_group_handler" {
  source = "./modules/action_group_handler"

  # --- AWS Context ---
  environment  = var.environment
  project_name = var.project_name
  region       = local.region

  # --- Lambda configuration ---
  lambda_runtime     = var.lambda_runtime
  lambda_timeout     = var.lambda_timeout
  lambda_memory_size = var.lambda_memory_size
  common_layer_arn   = aws_lambda_layer_version.common_layer.arn

  # -- Networking Inputs ---
  vpc_id                   = module.networking.vpc_id
  lambda_subnet_ids        = module.networking.lambda_subnet_ids
  lambda_security_group_id = module.networking.lambda_security_group_id

  # --- Database connection ---
  db_secret_arn     = module.database.db_secret_arn
  db_proxy_endpoint = module.database.db_proxy_endpoint

  # DynamoDB tables
  sessions_table_name    = module.database.sessions_table_name
  preferences_table_name = module.database.preferences_table_name

  # S3 bucket for documents and logos
  s3_bucket_name = module.documents_bucket.bucket_name

  # WhatsApp Cloud API credentials for media downloads
  whatsapp_access_token = var.whatsapp_access_token

  # Pass IAM policy documents from data sources
  lambda_trust_policy_json = data.aws_iam_policy_document.lambda_action_group_trust.json
  lambda_permissions_json  = data.aws_iam_policy_document.lambda_action_group_permissions.json
}

# =====================================================
# Module: Bedrock Agent
# =====================================================
module "bedrock_agent" {
  source = "./modules/bedrock_agent"

  # --- Agent Configuration ---
  environment        = var.environment
  project_name       = var.project_name
  aws_region         = local.region
  aws_account_id     = local.account_id
  agent_name         = var.agent_name
  agent_description  = var.agent_description
  agent_model_id     = var.agent_model_id
  agent_instructions = local.agent_instructions
  idle_session_ttl   = var.agent_idle_session_ttl

  # --- Alias Configuration ---
  alias_name = var.agent_alias_name


  # --- IAM Policy Inputs ---
  agent_trust_policy_json = data.aws_iam_policy_document.bedrock_agent_trust.json
  agent_permissions_json  = local.bedrock_agent_permissions_json

  # --- Action Group Configuration ---
  action_group_lambda_arn   = module.action_group_handler.function_arns["action_group_handler"]
  document_tools_lambda_arn = module.invoice_proxy.function_arn

  user_management_api_schema_json        = data.local_file.user_management_api_schema.content
  business_management_api_schema_json    = data.local_file.business_management_api_schema.content
  transaction_management_api_schema_json = data.local_file.transaction_management_api_schema.content
  product_management_api_schema_json     = data.local_file.product_management_api_schema.content
  documents_api_schema_json              = data.local_file.documents_api_schema.content

  # Ensure Lambda functions are created first
  depends_on = [module.action_group_handler]
}

# =====================================================
# Module: Twilio Handler (The Ingress Point)
# =====================================================
module "whatsapp_webhook_handler" {
  source = "./modules/whatsapp_webhook_handler"

  environment              = var.environment
  project_name             = var.project_name
  lambda_runtime           = var.lambda_runtime
  lambda_timeout           = var.lambda_timeout
  lambda_memory_size       = var.lambda_memory_size
  vpc_id                   = module.networking.vpc_id
  lambda_subnet_ids        = module.networking.lambda_subnet_ids
  lambda_security_group_id = module.networking.lambda_security_group_id
  common_layer_arn         = aws_lambda_layer_version.common_layer.arn

  # IAM Policies
  twilio_trust_policy_json = data.aws_iam_policy_document.twilio_lambda_trust.json
  twilio_permissions_json  = data.aws_iam_policy_document.twilio_lambda_permissions.json

  # API Gateway Integration
  api_gateway_id            = module.api_gateway.api_id
  api_gateway_stage_name    = var.api_gateway_stage_name
  api_gateway_execution_arn = module.api_gateway.execution_arn

  # Bedrock Agent Inputs
  bedrock_agent_id       = module.bedrock_agent.agent_id
  bedrock_agent_alias_id = module.bedrock_agent.alias_id

  # DynamoDB
  sessions_table_name     = module.database.sessions_table_name
  confirmation_table_name = module.confirmation_sessions.table_name

  # Database connection
  db_secret_arn = module.database.db_secret_arn

  # WhatsApp Cloud API
  whatsapp_access_token       = var.whatsapp_access_token
  whatsapp_number_id          = var.whatsapp_phone_number_id
  whatsapp_verification_token = var.whatsapp_verification_token

  # DynamoDB for Conversation History
  conversation_history_table_name = module.conversation_history_table.table_name
  conversation_history_table_arn  = module.conversation_history_table.table_arn

  # Ensure agent and confirmation table are created first
  depends_on = [module.bedrock_agent, module.confirmation_sessions, module.conversation_history_table]
}

# =====================================================
# Module: Documents S3 Bucket
# =====================================================
module "documents_bucket" {
  source = "./modules/documents_bucket"

  environment  = var.environment
  project_name = var.project_name
}

# =====================================================
# Module: URL Mappings Table (DynamoDB)
# =====================================================
module "url_shortener_table" {
  source = "./modules/url_shortener_table"

  environment  = var.environment
  project_name = var.project_name
}

# =====================================================
# Module: URL Shortener Lambda & API Gateway
# =====================================================
module "url_shortener" {
  source = "./modules/url_shortener"

  environment    = var.environment
  project_name   = var.project_name
  lambda_runtime = var.lambda_runtime

  url_mappings_table_name = module.url_shortener_table.table_name
  documents_bucket_name   = module.documents_bucket.bucket_name

  # IAM Policies
  lambda_trust_policy_json = data.aws_iam_policy_document.url_shortener_trust.json
  lambda_permissions_json  = data.aws_iam_policy_document.url_shortener_permissions.json

  depends_on = [module.url_shortener_table]
}

# =====================================================
# Module: Invoice Service (App Runner)
# =====================================================
module "invoice_service" {
  source = "./modules/invoice_service"

  environment        = var.environment
  project_name       = var.project_name
  database_url       = var.database_url
  subnet_ids         = module.networking.lambda_subnet_ids
  security_group_ids = [module.networking.lambda_security_group_id]
}

# =====================================================
# Module: Invoice Proxy Lambda
# =====================================================
module "invoice_proxy" {
  source = "./modules/invoice_proxy"

  environment    = var.environment
  project_name   = var.project_name
  lambda_runtime = var.lambda_runtime

  invoice_service_url   = module.invoice_service.service_url
  documents_bucket_name = module.documents_bucket.bucket_name
  documents_bucket_arn  = module.documents_bucket.bucket_arn

  # VPC configuration for database access
  vpc_id                   = module.networking.vpc_id
  lambda_subnet_ids        = module.networking.lambda_subnet_ids
  lambda_security_group_id = module.networking.lambda_security_group_id

  # Database configuration
  db_secret_arn     = module.database.db_secret_arn
  db_proxy_endpoint = module.database.db_proxy_endpoint

  # Common layer for rvlib access
  common_layer_arn = aws_lambda_layer_version.common_layer.arn

  # URL Shortener configuration
  url_mappings_table_name    = module.url_shortener_table.table_name
  url_mappings_table_arn     = module.url_shortener_table.table_arn
  url_shortener_api_endpoint = module.url_shortener.api_endpoint

  response_handler_lambda_name = module.whatsapp_response_handler.function_arn
  responder_lambda_arn         = module.whatsapp_response_handler.function_arn

  depends_on = [module.invoice_service, module.database, module.url_shortener]
}


# =====================================================
# Module: Conversation History Table (DynamoDB)
# =====================================================
module "conversation_history_table" {
  source = "./modules/conversation_history_table"

  environment  = var.environment
  project_name = var.project_name
}

module "whatsapp_response_handler" {
  source = "./modules/whatsapp_response_handler"

  environment    = var.environment
  project_name   = var.project_name
  lambda_runtime = var.lambda_runtime

  # VPC configuration for database access
  vpc_id                   = module.networking.vpc_id
  lambda_subnet_ids        = module.networking.lambda_subnet_ids
  lambda_security_group_id = module.networking.lambda_security_group_id

  # Database configuration
  db_secret_arn     = module.database.db_secret_arn
  db_proxy_endpoint = module.database.db_proxy_endpoint

  # Common layer for rvlib access
  common_layer_arn = aws_lambda_layer_version.common_layer.arn

  # WhatsApp Cloud API (Twilio removed as per new implementation)
  whatsapp_access_token       = var.whatsapp_access_token
  whatsapp_number_id          = var.whatsapp_phone_number_id
  whatsapp_verification_token = var.whatsapp_verification_token

  # DynamoDB for Conversation History
  conversation_history_table_name = module.conversation_history_table.table_name
  conversation_history_table_arn  = module.conversation_history_table.table_arn

  depends_on = [module.database, module.conversation_history_table]
}
