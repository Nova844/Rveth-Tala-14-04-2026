variable "environment" {
  description = "The deployment environment."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "public_subnet_id" {
  description = "The ID of a public subnet for the bastion host."
  type        = string
}

variable "lambda_security_group_id" {
  description = "The ID of the security group for the Lambda functions."
  type        = string
}