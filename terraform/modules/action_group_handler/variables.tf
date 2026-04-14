variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "region" {
  description = "The AWS region to deploy resources into."
  type        = string
}

# --- Naming and Configuration ---
variable "lambda_runtime" {
  description = "The runtime for the Lambda functions."
  type        = string
  default     = "python3.11"
}

variable "lambda_timeout" {
  description = "The timeout for the Lambda functions in seconds."
  type        = number
  default     = 30
}

variable "lambda_memory_size" {
  description = "The memory size for the Lambda functions in MB."
  type        = number
  default     = 256
}

# --- Lambda Layer Inputs ---
variable "common_layer_arn" {
  description = "The ARN of the common Lambda layer."
  type        = string
}

# --- Networking Inputs ---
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

# --- IAM Policy Inputs ---
variable "lambda_trust_policy_json" {
  description = "The JSON for the Lambda IAM role trust policy."
  type        = string
}

variable "lambda_permissions_json" {
  description = "The JSON for the Lambda IAM role permissions policy."
  type        = string
}

# --- Database & Secrets Inputs ---
variable "db_secret_arn" {
  description = "The ARN of the secret containing the database credentials."
  type        = string
}

variable "db_proxy_endpoint" {
  description = "The endpoint of the RDS Proxy for database connections."
  type        = string
}

variable "sessions_table_name" {
  description = "The name of the DynamoDB sessions table."
  type        = string

}

variable "preferences_table_name" {
  description = "The name of the DynamoDB preferences table."
  type        = string
}

# --- S3 and WhatsApp Inputs ---
variable "s3_bucket_name" {
  description = "The name of the S3 bucket for document and logo storage."
  type        = string
}

variable "whatsapp_access_token" {
  description = "WhatsApp Cloud API Access Token for downloading media."
  type        = string
  sensitive   = true
  default     = ""
}
