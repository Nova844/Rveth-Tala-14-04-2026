output "db_endpoint" {
  description = "The endpoint address of the RDS instance."
  value       = aws_db_instance.main.endpoint
  sensitive   = true
}

output "db_secret_arn" {
  description = "The ARN of the secret containing the database credentials."
  value       = aws_secretsmanager_secret.db_credentials.arn
}

output "db_instance_arn" {
  description = "The ARN of the RDS database instance. Used for IAM policies."
  value       = aws_db_instance.main.arn
}

# The user's original IAM policy was written for a cluster, so we will name this
# output `db_cluster_arn` for compatibility, even though it's an instance ARN.
output "db_cluster_arn" {
  description = "The ARN of the RDS database instance (named for policy compatibility)."
  value       = aws_db_instance.main.arn
}

output "sessions_table_name" {
  description = "The name of the DynamoDB sessions table."
  value       = aws_dynamodb_table.sessions.name
}

output "preferences_table_name" {
  description = "The name of the DynamoDB preferences table."
  value       = aws_dynamodb_table.preferences.name
}

output "db_proxy_endpoint" {
  description = "The endpoint of the RDS Proxy"
  value       = aws_db_proxy.main.endpoint
}