variable "environment" {
  description = "The deployment environment"
  type        = string
}

variable "project_name" {
  description = "The name of the project"
  type        = string
}

variable "lambda_runtime" {
  description = "Lambda runtime version"
  type        = string
}

variable "vpc_id" {
  description = "VPC ID for Lambda"
  type        = string
}

variable "lambda_subnet_ids" {
  description = "Subnet IDs for Lambda"
  type        = list(string)
}

variable "lambda_security_group_id" {
  description = "Security group ID for Lambda"
  type        = string
}

variable "db_secret_arn" {
  description = "ARN of database credentials secret"
  type        = string
}

variable "db_proxy_endpoint" {
  description = "RDS Proxy endpoint"
  type        = string
}

variable "common_layer_arn" {
  description = "ARN of common Lambda layer"
  type        = string
}

variable "whatsapp_number_id" {
  description = "Whatsapp Number ID"
  type        = string
}

variable "whatsapp_verification_token" {
  description = "Verification token for WhatsApp webhook"
  type        = string
}

variable "conversation_history_table_name" {
  description = "Name of the DynamoDB table for conversation history"
  type        = string
}

variable "conversation_history_table_arn" {
  description = "ARN of the DynamoDB table for conversation history"
  type        = string
  default     = ""
}

variable "whatsapp_access_token" {
  description = "Access token for WhatsApp Cloud API"
  type        = string
}
