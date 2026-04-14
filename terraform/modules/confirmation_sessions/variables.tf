variable "environment" {
  description = "Environment name (dev, staging, production)"
  type        = string
}

variable "project_name" {
  description = "Project name"
  type        = string
}

variable "enable_pitr" {
  description = "Enable point-in-time recovery for DynamoDB table"
  type        = bool
  default     = false
}
