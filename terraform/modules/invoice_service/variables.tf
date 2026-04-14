variable "environment" {
  description = "The deployment environment"
  type        = string
}

variable "project_name" {
  description = "The name of the project"
  type        = string
}

variable "database_url" {
  description = "The database URL"
  type        = string
}

variable "subnet_ids" {
  description = "List of subnet IDs for VPC connector"
  type        = list(string)
}

variable "security_group_ids" {
  description = "List of security group IDs for VPC connector"
  type        = list(string)
}
