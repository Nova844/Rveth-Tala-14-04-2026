variable "environment" {
  description = "The deployment environment (e.g., dev, prod)."
  type        = string
}

variable "project_name" {
  description = "The name of the project."
  type        = string
}

variable "stage_name" {
  description = "The name of the deployment stage (e.g., dev, v1, prod)."
  type        = string
  default     = "dev"
}

variable "enable_logging" {
  description = "Flag to enable detailed access logging for the API."
  type        = bool
  default     = true
}

variable "enable_xray_tracing" {
  description = "Flag to enable AWS X-Ray tracing for the API."
  type        = bool
  default     = true
}

variable "throttle_burst_limit" {
  description = "The burst limit for API throttling."
  type        = number
  default     = 100
}

variable "throttle_rate_limit" {
  description = "The steady-state rate limit for API throttling."
  type        = number
  default     = 50
}