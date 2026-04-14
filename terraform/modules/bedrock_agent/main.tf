terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
    null = {
      source = "hashicorp/null"
    }
  }
}

# =====================================================
# IAM Role and Policy for the Bedrock Agent
# =====================================================
resource "aws_iam_role" "agent_exec_role" {
  name               = "${var.environment}-${var.project_name}-bedrock-agent-role"
  assume_role_policy = var.agent_trust_policy_json
}

resource "aws_iam_policy" "agent_permissions_policy" {
  name   = "${var.environment}-${var.project_name}-bedrock-agent-policy"
  policy = var.agent_permissions_json
}

resource "aws_iam_role_policy_attachment" "agent_permissions" {
  role       = aws_iam_role.agent_exec_role.name
  policy_arn = aws_iam_policy.agent_permissions_policy.arn
}

# This policy now allows the agent to invoke BOTH action group Lambda functions.
resource "aws_iam_policy" "lambda_invoke_policy" {
  name = "${var.environment}-${var.project_name}-agent-lambda-invoke-policy"
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Action = "lambda:InvokeFunction",
      Effect = "Allow",
      Resource = [
        var.action_group_lambda_arn,
        var.document_tools_lambda_arn
      ]
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_invoke" {
  role       = aws_iam_role.agent_exec_role.name
  policy_arn = aws_iam_policy.lambda_invoke_policy.arn
}

# =====================================================
# Bedrock Agent Resource
# =====================================================
resource "aws_bedrockagent_agent" "main" {
  agent_name       = var.agent_name
  description      = var.agent_description
  foundation_model = var.agent_model_id

  memory_configuration {
    enabled_memory_types = ["SESSION_SUMMARY"]
    storage_days         = 30
  }



  agent_resource_role_arn = aws_iam_role.agent_exec_role.arn

  instruction                 = var.agent_instructions
  idle_session_ttl_in_seconds = var.idle_session_ttl

  depends_on = [aws_iam_role_policy_attachment.agent_permissions]
}

# =====================================================
# Bedrock Agent Action Groups
# =====================================================

# 0. Built-in UserInput Action Group (enables confirmation flows)
# This allows the agent to return control and ask for user confirmation
resource "aws_bedrockagent_agent_action_group" "user_input" {
  agent_id                      = aws_bedrockagent_agent.main.agent_id
  agent_version                 = "DRAFT"
  action_group_name             = "UserInputAction"
  action_group_state            = "ENABLED"
  skip_resource_in_use_check    = true
  parent_action_group_signature = "AMAZON.UserInput"
  prepare_agent                 = false

  # Note: description cannot be provided when using parent_action_group_signature
}

# 1. Action Group for User Management (profile, business listing)
resource "aws_bedrockagent_agent_action_group" "user_management" {
  agent_id          = aws_bedrockagent_agent.main.agent_id
  agent_version     = "DRAFT"
  action_group_name = "UserManagement"
  prepare_agent     = false # Disable auto-prepare; controlled by null_resource

  action_group_executor {
    lambda = var.action_group_lambda_arn
  }

  api_schema {
    payload = var.user_management_api_schema_json
  }
}

# 2. Action Group for Business Management (creation, updates, numbering)
resource "aws_bedrockagent_agent_action_group" "business_management" {
  agent_id          = aws_bedrockagent_agent.main.agent_id
  agent_version     = "DRAFT"
  action_group_name = "BusinessManagement"
  prepare_agent     = false # Disable auto-prepare; controlled by null_resource

  action_group_executor {
    lambda = var.action_group_lambda_arn
  }

  api_schema {
    payload = var.business_management_api_schema_json
  }
}

# 3. Action Group for Transaction Management (recording, querying)
resource "aws_bedrockagent_agent_action_group" "transaction_management" {
  agent_id          = aws_bedrockagent_agent.main.agent_id
  agent_version     = "DRAFT"
  action_group_name = "TransactionManagement"
  prepare_agent     = false # Disable auto-prepare; controlled by null_resource

  action_group_executor {
    lambda = var.action_group_lambda_arn
  }

  api_schema {
    payload = var.transaction_management_api_schema_json
  }
}

# 4. Action Group for Product Management (create, update, delete, list)
resource "aws_bedrockagent_agent_action_group" "product_management" {
  agent_id          = aws_bedrockagent_agent.main.agent_id
  agent_version     = "DRAFT"
  action_group_name = "ProductManagement"
  prepare_agent     = false # Disable auto-prepare; controlled by null_resource

  action_group_executor {
    lambda = var.action_group_lambda_arn
  }

  api_schema {
    payload = var.product_management_api_schema_json
  }
}

# 4. Action Group for document generation (invoices, receipts)
resource "aws_bedrockagent_agent_action_group" "document_tools" {
  agent_id          = aws_bedrockagent_agent.main.agent_id
  agent_version     = "DRAFT"
  action_group_name = "DocumentTools"
  prepare_agent     = false # Disable auto-prepare; controlled by null_resource

  action_group_executor {
    lambda = var.document_tools_lambda_arn
  }

  api_schema {
    payload = var.documents_api_schema_json
  }
}

# =====================================================
# Bedrock Agent Alias (for deployment)
# =====================================================

# First, prepare the agent whenever the instructions or schemas change.
# This creates a new numbered version of the DRAFT agent.
resource "null_resource" "prepare_agent" {
  triggers = {
    agent_instruction                 = md5(var.agent_instructions)
    user_management_api_schema        = md5(aws_bedrockagent_agent_action_group.user_management.api_schema[0].payload)
    business_management_api_schema    = md5(aws_bedrockagent_agent_action_group.business_management.api_schema[0].payload)
    transaction_management_api_schema = md5(aws_bedrockagent_agent_action_group.transaction_management.api_schema[0].payload)
    product_management_api_schema     = md5(aws_bedrockagent_agent_action_group.product_management.api_schema[0].payload)
    documents_api_schema              = md5(aws_bedrockagent_agent_action_group.document_tools.api_schema[0].payload)
  }

  provisioner "local-exec" {
    command = <<-EOT
      echo "Preparing Bedrock agent ${aws_bedrockagent_agent.main.agent_id}..."
      sleep 20 && aws bedrock-agent prepare-agent \
        --agent-id ${aws_bedrockagent_agent.main.agent_id} \
        --region ${var.aws_region}
      echo "Agent preparation complete"
    EOT
  }

  # This depends on the action groups being defined in the DRAFT version first.
  depends_on = [
    aws_bedrockagent_agent_action_group.user_input,
    aws_bedrockagent_agent_action_group.user_management,
    aws_bedrockagent_agent_action_group.business_management,
    aws_bedrockagent_agent_action_group.transaction_management,
    aws_bedrockagent_agent_action_group.product_management,
    aws_bedrockagent_agent_action_group.document_tools
  ]
}

# Second, create or update the alias to point to the latest version.
resource "aws_bedrockagent_agent_alias" "main" {
  agent_id         = aws_bedrockagent_agent.main.agent_id
  agent_alias_name = var.alias_name
  description      = "Production alias for ${var.agent_name}"

  # This is the crucial part. The alias creation/update now explicitly
  # depends on the prepare_agent step completing successfully.
  depends_on = [null_resource.prepare_agent]

  # We no longer need replace_triggered_by because any change that triggers
  # 'prepare_agent' will implicitly cause the alias to be updated on the next apply.
  # The 'prepare-agent' step itself doesn't output a version number, so a simple update is sufficient.
  # We will rely on running 'apply' again if 'prepare' runs.
}

# =====================================================
# Lambda Permissions for Bedrock Agent
# =====================================================

# 1. Allow the Agent to invoke the Action Group Handler Lambda (for user, business, transaction management)
resource "aws_lambda_permission" "bedrock_invoke_action_group_handler" {
  statement_id  = "AllowBedrockAgentInvokeActionGroupHandler"
  action        = "lambda:InvokeFunction"
  function_name = var.action_group_lambda_arn
  principal     = "bedrock.amazonaws.com"
  source_arn    = "arn:aws:bedrock:${var.aws_region}:${var.aws_account_id}:agent/${aws_bedrockagent_agent.main.agent_id}"
}

# 2. Allow the Agent to invoke the Document Tools Lambda (Invoice Proxy)
resource "aws_lambda_permission" "bedrock_invoke_document_tools" {
  statement_id  = "AllowBedrockAgentInvokeDocumentTools"
  action        = "lambda:InvokeFunction"
  function_name = var.document_tools_lambda_arn
  principal     = "bedrock.amazonaws.com"
  source_arn    = "arn:aws:bedrock:${var.aws_region}:${var.aws_account_id}:agent/${aws_bedrockagent_agent.main.agent_id}"
}

# Note: This permission is created here in the bedrock_agent module (instead of in invoice_proxy module)
# to avoid circular dependency. The invoice_proxy Lambda needs to exist before the Bedrock agent,
# but the permission can only be created after the agent exists (because it needs the agent_id).
