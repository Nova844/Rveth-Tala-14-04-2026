output "table_name" {
  description = "The name of the URL mappings DynamoDB table"
  value       = aws_dynamodb_table.url_mappings.name
}

output "table_arn" {
  description = "The ARN of the URL mappings DynamoDB table"
  value       = aws_dynamodb_table.url_mappings.arn
}
