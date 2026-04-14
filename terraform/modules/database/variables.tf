variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "aws_region" {
  description = "The AWS region where resources are deployed."
  type        = string
}

variable "aws_account_id" {
  description = "The AWS Account ID."
  type        = string
}

# --- Networking Inputs ---
variable "db_subnet_group_name" {
  description = "The name of the DB Subnet Group to use."
  type        = string
}

variable "vpc_id" {
  description = "The ID of the VPC to deploy the database into."
  type        = string
}

variable "database_subnet_ids" {
  description = "A list of subnet IDs for the database."
  type        = list(string)
}

variable "database_security_group_id" {
  description = "The ID of the security group to attach to the database."
  type        = string
}

# --- RDS Configuration Inputs ---
variable "db_instance_class" {
  description = "The instance class for the RDS database."
  type        = string
  default     = "db.t3.micro"
}

variable "db_allocated_storage" {
  description = "The initial allocated storage for the database in GB."
  type        = number
  default     = 20
}

variable "db_backup_retention_days" {
  description = "Number of days to retain backups."
  type        = number
  default     = 7
}

variable "db_multi_az" {
  description = "Flag to specify if the database should be multi-AZ."
  type        = bool
  default     = false # Set to true for production
}

variable "db_deletion_protection" {
  description = "Flag to protect the database from accidental deletion."
  type        = bool
  default     = false # Set to true for production
}