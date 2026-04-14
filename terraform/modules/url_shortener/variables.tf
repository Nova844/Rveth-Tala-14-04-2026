variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "lambda_runtime" {
  description = "The runtime for the Lambda function."
  type        = string
}

variable "url_mappings_table_name" {
  description = "The name of the DynamoDB URL mappings table."
  type        = string
}

variable "documents_bucket_name" {
  description = "The name of the S3 documents bucket."
  type        = string
}

variable "lambda_trust_policy_json" {
  description = "The JSON for the Lambda IAM role trust policy."
  type        = string
}

variable "lambda_permissions_json" {
  description = "The JSON for the Lambda IAM role permissions policy."
  type        = string
}
