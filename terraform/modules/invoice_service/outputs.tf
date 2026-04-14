output "service_url" {
  description = "The URL of the App Runner service"
  value       = "https://${aws_apprunner_service.invoice_service.service_url}"
}

output "service_arn" {
  description = "The ARN of the App Runner service"
  value       = aws_apprunner_service.invoice_service.arn
}

output "ecr_repository_url" {
  description = "The URL of the ECR repository"
  value       = aws_ecr_repository.invoice_service.repository_url
}