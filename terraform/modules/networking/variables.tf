variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "aws_region" {
  description = "The AWS region to deploy resources in."
  type        = string
}

variable "aws_account_id" {
  description = "The AWS account ID where resources will be deployed."
  type        = string
}

variable "create_vpc" {
  description = "A boolean flag to control whether a new VPC is created."
  type        = bool
  default     = true
}

variable "vpc_cidr" {
  description = "The CIDR block for the new VPC. Required if create_vpc is true."
  type        = string
  default     = null
}

variable "existing_vpc_id" {
  description = "The ID of an existing VPC to use. Required if create_vpc is false."
  type        = string
  default     = null
}

variable "existing_lambda_subnet_ids" {
  description = "Existing subnet IDs for Lambda functions when not creating VPC"
  type        = list(string)
  default     = []
}

variable "existing_database_subnet_ids" {
  description = "Existing subnet IDs for database when not creating VPC"
  type        = list(string)
  default     = []
}