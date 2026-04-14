variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

# Lambda Config
variable "lambda_runtime" {
  description = "The runtime for the Lambda functions."
  type        = string
}
variable "lambda_timeout" {
  description = "The timeout for the Lambda functions in seconds."
  type        = number
}
variable "lambda_memory_size" {
  description = "The memory size for the Lambda functions in MB."
  type        = number
}

# Lambda Layer
variable "common_layer_arn" {
  description = "The ARN of the common Lambda layer."
  type        = string
}

# Networking
variable "vpc_id" {
  description = "The ID of the VPC to deploy the functions into."
  type        = string
}
variable "lambda_subnet_ids" {
  description = "A list of subnet IDs for the Lambda functions."
  type        = list(string)
}
variable "lambda_security_group_id" {
  description = "The ID of the security group to attach to the functions."
  type        = string
}

# IAM Policies
variable "twilio_trust_policy_json" {
  description = "The JSON for the Twilio IAM role trust policy."
  type        = string
}
variable "twilio_permissions_json" {
  description = "The JSON for the Twilio IAM role permissions policy."
  type        = string
}

# API Gateway
variable "api_gateway_id" {
  description = "The ID of the API Gateway."
  type        = string
}
variable "api_gateway_stage_name" {
  description = "The name of the API Gateway stage."
  type        = string
}
variable "api_gateway_execution_arn" {
  description = "The execution ARN of the API Gateway."
  type        = string
}

# Bedrock Agent Inputs
variable "bedrock_agent_id" {
  description = "The ID of the Bedrock agent."
  type        = string
}
variable "bedrock_agent_alias_id" {
  description = "The alias ID of the Bedrock agent."
  type        = string
}

# DynamoDB
variable "sessions_table_name" {
  description = "The name of the DynamoDB sessions table."
  type        = string
}

variable "confirmation_table_name" {
  description = "Name of the DynamoDB table for pending confirmations"
  type        = string
}

variable "conversation_history_table_name" {
  description = "Name of the DynamoDB table for conversation history"
  type        = string
}

variable "conversation_history_table_arn" {
  description = "ARN of the DynamoDB table for conversation history"
  type        = string
  default     = "" # Optional if simpler policy used, but good practice
}

# Database
variable "db_secret_arn" {
  description = "The ARN of the database secret in AWS Secrets Manager."
  type        = string
}

variable "whatsapp_number_id" {
  description = "Whatsapp Number ID"
  type        = string
}

variable "whatsapp_verification_token" {
  description = "Whatsapp Verification Token"
  type        = string
}

variable "whatsapp_access_token" {
  description = "Whatsapp Access Token"
  type        = string
}
