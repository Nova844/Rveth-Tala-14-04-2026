output "function_arn" {
  description = "ARN of the invoice proxy Lambda function"
  value       = aws_lambda_function.invoice_proxy.arn
}

output "function_name" {
  description = "Name of the invoice proxy Lambda function"
  value       = aws_lambda_function.invoice_proxy.function_name
}