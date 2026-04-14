output "function_arn" {
  description = "ARN of the Twilio response handler Lambda function"
  value       = aws_lambda_function.whatsapp_response_handler.arn
}

output "function_name" {
  description = "Name of the Twilio response handler Lambda function"
  value       = aws_lambda_function.whatsapp_response_handler.function_name
}

output "function_invoke_arn" {
  description = "Invoke ARN of the Twilio response handler Lambda function"
  value       = aws_lambda_function.whatsapp_response_handler.invoke_arn
}

