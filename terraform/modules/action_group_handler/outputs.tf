output "function_arns" {
  description = "A map of the created Lambda function ARNs."
  value = {
    action_group_handler = aws_lambda_function.action_group_handler.arn
  }
}

output "function_names" {
  description = "A map of the created Lambda function names."
  value = {
    action_group_handler = aws_lambda_function.action_group_handler.function_name
  }
}