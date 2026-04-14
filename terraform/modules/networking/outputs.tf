output "vpc_id" {
  description = "The ID of the VPC."
  value       = local.vpc_id
}

output "vpc_arn" {
  description = "The ARN of the VPC."
  # If we created the VPC, use its ARN. If not, construct it.
  value = var.create_vpc ? aws_vpc.main[0].arn : "arn:aws:ec2:${var.aws_region}:${var.aws_account_id}:vpc/${var.existing_vpc_id}"
}

output "lambda_subnet_ids" {
  description = "A list of the private subnet IDs for Lambda functions."
  value       = aws_subnet.lambda[*].id
}

output "database_subnet_ids" {
  description = "A list of the private subnet IDs for the database."
  value       = aws_subnet.database[*].id
}

output "lambda_security_group_id" {
  description = "The ID of the security group for Lambda functions."
  value       = aws_security_group.lambda.id
}

output "database_security_group_id" {
  description = "The ID of the security group for the database."
  value       = aws_security_group.database.id
}

output "db_subnet_group_name" {
  description = "The name of the DB Subnet Group."
  # The [0] is needed because the resource is created with count=1
  value       = var.create_vpc ? aws_db_subnet_group.main[0].name : null
}

output "public_subnet_ids" {
  description = "A list of the public subnet IDs."
  # The [*] is a splat expression that gets the ID from every public subnet created
  value       = aws_subnet.public[*].id
}