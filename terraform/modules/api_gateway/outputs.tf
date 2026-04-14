output "api_id" {
  description = "The ID of the API Gateway."
  value       = aws_apigatewayv2_api.main.id
}

output "invoke_url" {
  description = "The base URL for invoking the API."
  value       = aws_apigatewayv2_stage.main.invoke_url
}

output "execution_arn" {
  description = "The ARN for executing the API. Used for Lambda permissions."
  value       = aws_apigatewayv2_api.main.execution_arn
}