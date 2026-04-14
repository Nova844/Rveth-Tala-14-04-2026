output "function_name" {
  description = "The name of the URL shortener Lambda function"
  value       = aws_lambda_function.url_shortener.function_name
}

output "function_arn" {
  description = "The ARN of the URL shortener Lambda function"
  value       = aws_lambda_function.url_shortener.arn
}

output "api_endpoint" {
  description = "The API Gateway endpoint URL for the URL shortener"
  value       = aws_apigatewayv2_api.url_shortener.api_endpoint
}

output "api_id" {
  description = "The ID of the API Gateway HTTP API"
  value       = aws_apigatewayv2_api.url_shortener.id
}
