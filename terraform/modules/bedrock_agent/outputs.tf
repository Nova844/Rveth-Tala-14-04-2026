output "agent_id" {
  description = "The ID of the created Bedrock Agent."
  value       = aws_bedrockagent_agent.main.agent_id
}

output "alias_id" {
  description = "The ID of the 'live' alias for the Bedrock Agent."
  value       = aws_bedrockagent_agent_alias.main.id
}

output "alias_arn" {
  description = "The ARN of the 'live' alias for the Bedrock Agent."
  value       = aws_bedrockagent_agent_alias.main.agent_alias_arn
}
