# =====================================================
# Root Variables for Tala Financial Assistant
# File: variables.tf
# =====================================================

# =====================================================
# General Configuration
# =====================================================
variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "eu-west-1"
}

variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "tala-financial"
}

variable "tags" {
  description = "Common tags to apply to all resources"
  type        = map(string)
  default = {
    Project   = "Tala Financial Assistant"
    ManagedBy = "Terraform"
    Owner     = "RVETH"
  }
}

# =====================================================
# Networking Configuration
# =====================================================
variable "create_vpc" {
  description = "Whether to create a new VPC"
  type        = bool
  default     = true
}

variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "existing_vpc_id" {
  description = "ID of existing VPC (if not creating new)"
  type        = string
  default     = ""
}

variable "existing_subnet_ids" {
  description = "List of existing subnet IDs (if not creating new)"
  type        = list(string)
  default     = []
}

# =====================================================
# Database Configuration (RDS PostgreSQL)
# =====================================================
variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
}

variable "db_allocated_storage" {
  description = "Allocated storage in GB"
  type        = number
  default     = 20
}

variable "db_backup_retention_days" {
  description = "Number of days to retain backups"
  type        = number
  default     = 7
}

variable "db_multi_az" {
  description = "Enable Multi-AZ deployment"
  type        = bool
  default     = false
}

variable "db_deletion_protection" {
  description = "Enable deletion protection"
  type        = bool
  default     = false
}

# =====================================================
# Bedrock Agent Configuration
# =====================================================
variable "agent_name" {
  description = "Name for the Bedrock agent"
  type        = string
  default     = "Tala-Financial-Assistant"
}

variable "agent_description" {
  description = "Description for the Bedrock agent"
  type        = string
  default     = "AI-powered financial assistant for Nigerian small business owners"
}

variable "agent_model_id" {
  description = "Model identifier for Bedrock agent"
  type        = string
  default     = "arn:aws:bedrock:eu-west-1:203010226071:inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "agent_idle_session_ttl" {
  description = "Session TTL in seconds"
  type        = number
  default     = 1800 # 30 minutes
}

variable "agent_alias_name" {
  description = "Name for the agent alias"
  type        = string
  default     = "LIVE"
}

variable "agent_alias_description" {
  description = "Description for the agent alias"
  type        = string
  default     = "Live deployment of Tala financial assistant"
}

# =====================================================
# Lambda Configuration
# =====================================================
variable "lambda_runtime" {
  description = "Lambda runtime version"
  type        = string
  default     = "python3.10"
}

variable "lambda_timeout" {
  description = "Default Lambda timeout in seconds"
  type        = number
  default     = 30
}

variable "lambda_memory_size" {
  description = "Default Lambda memory size in MB"
  type        = number
  default     = 256
}

variable "lambda_log_retention_days" {
  description = "CloudWatch logs retention in days"
  type        = number
  default     = 7
}

# =====================================================
# API Gateway Configuration
# =====================================================
variable "api_gateway_stage_name" {
  description = "API Gateway stage name"
  type        = string
  default     = "v1"
}

variable "enable_api_gateway_logging" {
  description = "Enable detailed CloudWatch logging for API Gateway"
  type        = bool
  default     = true
}

variable "enable_xray_tracing" {
  description = "Enable X-Ray tracing for API Gateway and Lambda"
  type        = bool
  default     = true
}

variable "api_throttle_burst_limit" {
  description = "API Gateway throttle burst limit"
  type        = number
  default     = 100
}

variable "api_throttle_rate_limit" {
  description = "API Gateway throttle rate limit"
  type        = number
  default     = 50
}

# =====================================================
# S3 Configuration (for documents)
# =====================================================
variable "documents_bucket_name" {
  description = "S3 bucket name for documents (will be prefixed with environment)"
  type        = string
  default     = "tala-documents"
}

variable "enable_s3_versioning" {
  description = "Enable versioning for S3 bucket"
  type        = bool
  default     = true
}

variable "s3_lifecycle_days" {
  description = "Days before transitioning to IA storage"
  type        = number
  default     = 90
}

# =====================================================
# Monitoring & Alerts
# =====================================================
variable "enable_monitoring" {
  description = "Enable CloudWatch monitoring and alarms"
  type        = bool
  default     = true
}

variable "alarm_email" {
  description = "Email address for CloudWatch alarm notifications"
  type        = string
  default     = ""
}

variable "enable_enhanced_monitoring" {
  description = "Enable enhanced RDS monitoring"
  type        = bool
  default     = false
}

# =====================================================
# Security Configuration
# =====================================================
variable "allowed_ip_ranges" {
  description = "IP ranges allowed to access resources (for development)"
  type = list(object({
    cidr        = string
    description = string
  }))
  default = []
}

variable "enable_secrets_rotation" {
  description = "Enable automatic rotation of database secrets"
  type        = bool
  default     = false
}

variable "kms_key_arn" {
  description = "ARN of KMS key for encryption (uses AWS managed key if not specified)"
  type        = string
  default     = ""
}

# =====================================================
# Twilio Integration
# =====================================================
variable "whatsapp_webhook_path" {
  description = "Path for Twilio webhook endpoint"
  type        = string
  default     = "/webhook"
}

variable "twilio_account_sid" {
  description = "Twilio Account SID for authenticating media downloads from WhatsApp"
  type        = string
  default     = ""
}

variable "twilio_auth_token" {
  description = "Twilio Auth Token for authenticating media downloads from WhatsApp"
  type        = string
  sensitive   = true
  default     = ""
}

variable "twilio_from_number" {
  description = "Twilio From Number (WhatsApp enabled) for sending messages"
  type        = string
  default     = ""
}

# =====================================================
# WhatsApp Cloud API
# =====================================================
variable "whatsapp_access_token" {
  description = "WhatsApp Cloud API access token"
  type        = string
  sensitive   = true
  default     = ""
}

variable "whatsapp_phone_number_id" {
  description = "WhatsApp Cloud API phone number ID"
  type        = string
  default     = ""
}

variable "whatsapp_verification_token" {
  description = "WhatsApp Cloud API verification token"
  type        = string
  default     = ""
}

# =====================================================
# Feature Flags
# =====================================================
variable "enable_document_processing" {
  description = "Enable document processing with Textract"
  type        = bool
  default     = false
}

variable "enable_inventory_tracking" {
  description = "Enable inventory tracking features"
  type        = bool
  default     = false
}

variable "allowed_ssh_cidr" {
  description = "CIDR block of your IP for SSH access to the bastion. Find yours at https://www.whatismyip.com/"
  type        = list(string)
}

variable "ssh_key_name" {
  description = "Name of the EC2 key pair you have created in the AWS console for SSH."
  type        = string
}

variable "twilio_secret_arn" {
  description = "ARN of Twilio credentials secret"
  type        = string

}

variable "database_url" {
  description = "Database URL"
  type        = string
}
