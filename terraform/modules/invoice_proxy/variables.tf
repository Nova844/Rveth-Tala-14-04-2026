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

variable "invoice_service_url" {
  description = "URL of the App Runner invoice service"
  type        = string
}

variable "documents_bucket_name" {
  description = "Name of S3 bucket for documents"
  type        = string
}

variable "documents_bucket_arn" {
  description = "ARN of S3 bucket for documents"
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

variable "url_mappings_table_name" {
  description = "Name of DynamoDB URL mappings table"
  type        = string
}

variable "url_mappings_table_arn" {
  description = "ARN of DynamoDB URL mappings table"
  type        = string
}

variable "url_shortener_api_endpoint" {
  description = "API Gateway endpoint URL for URL shortener"
  type        = string
}

variable "response_handler_lambda_name" {
  description = "Name of the Twilio response handler Lambda function"
  type        = string
}

variable "responder_lambda_arn" {
  description = "ARN of the Twilio response handler Lambda function"
  type        = string
}
