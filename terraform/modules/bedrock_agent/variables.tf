variable "environment" {
  description = "The deployment environment."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "aws_region" {
  description = "The AWS region."
  type        = string
}

variable "aws_account_id" {
  description = "The AWS Account ID."
  type        = string
}

# --- Agent Configuration ---
variable "agent_name" {
  description = "The name for the Bedrock Agent."
  type        = string
}

variable "agent_description" {
  description = "The description for the Bedrock Agent."
  type        = string
}

variable "agent_model_id" {
  description = "The foundation model ID for the agent to use (e.g., anthropic.claude-3-sonnet-20240229-v1:0)."
  type        = string
}

variable "agent_instructions" {
  description = "The instructions for the agent."
  type        = string
}

variable "idle_session_ttl" {
  description = "The idle session timeout in seconds for the agent."
  type        = number
  default     = 3600 # 1 hour
}

# --- Alias Configuration ---
variable "alias_name" {
  description = "The name of the agent alias (e.g., 'live')."
  type        = string
  default     = "live"
}

# --- Action Group Configuration ---
variable "action_group_lambda_arn" {
  description = "ARN of the Lambda function for all financial action groups (user, business, transaction management)."
  type        = string
}

variable "user_management_api_schema_json" {
  description = "The OpenAPI schema JSON content for the UserManagement action group."
  type        = string
}

variable "business_management_api_schema_json" {
  description = "The OpenAPI schema JSON content for the BusinessManagement action group."
  type        = string
}

variable "transaction_management_api_schema_json" {
  description = "The OpenAPI schema JSON content for the TransactionManagement action group."
  type        = string
}

variable "product_management_api_schema_json" {
  description = "The OpenAPI schema JSON content for the ProductManagement action group."
  type        = string
}

variable "document_tools_lambda_arn" {
  description = "ARN of the Lambda function for the DocumentTools action group (e.g., invoice_proxy)."
  type        = string
}

variable "documents_api_schema_json" {
  description = "The OpenAPI schema JSON content for the DocumentTools action group."
  type        = string
}

# --- IAM Policy Inputs ---
variable "agent_trust_policy_json" {
  description = "The JSON for the Bedrock Agent IAM role trust policy."
  type        = string
}

variable "agent_permissions_json" {
  description = "The JSON for the Bedrock Agent IAM role permissions policy."
  type        = string
}
