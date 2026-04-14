# =====================================================
# Root outputs.tf
# =====================================================

output "database_endpoint" {
  description = "RDS database endpoint"
  value       = module.database.db_endpoint
  sensitive   = true
}

output "api_gateway_url" {
  description = "API Gateway base URL"
  value       = module.api_gateway.invoke_url
}

output "bastion_instance_id" {
  description = "Public IP of the bastion host"
  value       = length(module.bastion) > 0 ? module.bastion[0].instance_id : "Bastion not deployed"
}

output "bedrock_agent_id" {
  description = "Bedrock Agent ID"
  value       = module.bedrock_agent.agent_id
}

output "bedrock_agent_alias_id" {
  description = "Bedrock Agent Alias ID"
  value       = module.bedrock_agent.alias_id
}

output "action_group_handler" {
  description = "Names of deployed action group functions"
  value       = module.action_group_handler.function_names
}

output "whatsapp_webhook_url" {
  description = "URL for WhatsApp webhook"
  value       = var.whatsapp_webhook_path != "" ? "${module.api_gateway.invoke_url}${var.whatsapp_webhook_path}" : "Not configured"
}

output "bastion_public_ip" {
  description = "Public IP of the bastion host"
  value       = length(module.bastion) > 0 ? module.bastion[0].public_ip : "Bastion not deployed"
}

output "invoice_service_url" {
  description = "Public url for invoice service"
  value       = module.invoice_service.service_url
}

output "invoice_ecr_repository_url" {
  description = "Invoice service ECR repository URL"
  value       = module.invoice_service.ecr_repository_url

}

output "invoice_proxy_arn" {
  description = "Invoice proxy ARN"
  value       = module.invoice_proxy.function_arn
}

output "invoice_proxy_name" {
  description = "Invoice proxy name"
  value       = module.invoice_proxy.function_name
}

output "documents_bucket_name" {
  description = "Document bucket name"
  value       = module.documents_bucket.bucket_name
}

output "responder_lambda_arn" {
  description = "ARN of the Twilio response handler Lambda function"
  value       = module.whatsapp_response_handler.function_arn
}
