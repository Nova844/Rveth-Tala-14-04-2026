# Infrastructure Guide

This guide provides comprehensive documentation for the Tala Financial Assistant infrastructure managed by Terraform.

## Table of Contents

- [Infrastructure Overview](#infrastructure-overview)
- [Architecture Diagram](#architecture-diagram)
- [Infrastructure Components](#infrastructure-components)
- [Getting Started](#getting-started)
- [How to Modify Resources](#how-to-modify-resources)
- [How to Add New Resources](#how-to-add-new-resources)
- [Team Collaboration](#team-collaboration)
- [Best Practices](#best-practices)
- [Troubleshooting](#troubleshooting)

---

## Infrastructure Overview

The Tala Financial Assistant uses a **modular Terraform architecture** to manage AWS infrastructure. The system is designed as an AI-powered chatbot for Nigerian small business owners, accessible via WhatsApp through Twilio.

### Key Technologies

- **Infrastructure as Code**: Terraform (>= 1.5.0)
- **Cloud Provider**: AWS (eu-west-1 region)
- **AI/ML**: Amazon Bedrock (Claude 3 Haiku)
- **Database**: PostgreSQL (RDS) + DynamoDB
- **Serverless**: AWS Lambda + API Gateway
- **Messaging**: Twilio WhatsApp Business API
- **Document Processing**: AWS Textract, S3
- **Invoicing**: AWS App Runner (containerized service)

### Environment Support

- **dev**: Development environment (current)
- **staging**: Staging environment (planned)
- **prod**: Production environment (planned)

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                           User Layer                                 │
│  WhatsApp User ──> Twilio ──> API Gateway ──> Twilio Lambda        │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         AI Agent Layer                               │
│            Amazon Bedrock Agent (Claude 3 Haiku)                    │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Action Groups:                                              │  │
│  │  • User Management    • Business Management                  │  │
│  │  • Transaction Mgmt   • Document Tools                       │  │
│  │  • User Input (Return Control)                               │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                │                                    │
                ▼                                    ▼
┌─────────────────────────────┐    ┌──────────────────────────────────┐
│   Business Logic Layer      │    │    Document Processing Layer     │
│                             │    │                                  │
│  Action Group Handler       │    │  Invoice Proxy Lambda            │
│  (Lambda in VPC)            │    │  ├─> Invoice Service (App Runner)│
│                             │    │  ├─> URL Shortener               │
│  • Database Operations      │    │  └─> Document Processor          │
│  • User/Business/Trans Mgmt │    │                                  │
│  • Logo Upload/Management   │    └──────────────────────────────────┘
└─────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Data Layer                                   │
│                                                                      │
│  ┌──────────────┐  ┌───────────────┐  ┌────────────┐  ┌─────────┐ │
│  │ PostgreSQL   │  │  DynamoDB     │  │    S3      │  │Secrets  │ │
│  │   (RDS)      │  │               │  │  Bucket    │  │Manager  │ │
│  │              │  │ • Sessions    │  │            │  │         │ │
│  │ • Users      │  │ • Preferences │  │ • Docs     │  │ • DB    │ │
│  │ • Businesses │  │ • Confirm     │  │ • Logos    │  │  Creds  │ │
│  │ • Trans      │  │ • URL Maps    │  │ • Invoices │  │         │ │
│  │ • Invoices   │  │               │  │            │  │         │ │
│  └──────────────┘  └───────────────┘  └────────────┘  └─────────┘ │
│         ▲                                                            │
│         │                                                            │
│  ┌──────────────┐                                                   │
│  │ RDS Proxy    │  (Connection pooling for Lambda)                  │
│  └──────────────┘                                                   │
└─────────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Network & Security Layer                        │
│                                                                      │
│  VPC (10.0.0.0/16)                                                  │
│  ├─ Public Subnets (2 AZs)     ─── Internet Gateway                │
│  ├─ Private Subnets (Lambda)   ─── NAT Gateway                     │
│  ├─ Database Subnets (RDS)                                         │
│  │                                                                  │
│  VPC Endpoints (SSM):                                              │
│  ├─ com.amazonaws.eu-west-1.ssm                                    │
│  ├─ com.amazonaws.eu-west-1.ssmmessages                            │
│  └─ com.amazonaws.eu-west-1.ec2messages                            │
│                                                                      │
│  Bastion Host (Optional):                                          │
│  └─ EC2 t3.nano (SSM Session Manager access to RDS)               │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Infrastructure Components

### 1. Networking Module (`modules/networking/`)

**Purpose**: Creates the VPC, subnets, security groups, and network connectivity.

**Resources**:
- VPC with DNS support enabled
- 2 Public Subnets (for bastion, NAT gateway)
- 2 Private Lambda Subnets (for Lambda functions)
- 2 Database Subnets (for RDS)
- Internet Gateway (for public subnet access)
- NAT Gateway (for private subnet internet access)
- 3 VPC Endpoints for SSM (bastion connectivity)
- Security Groups for Lambda, Database, and VPC Endpoints

**Outputs**:
- `vpc_id`, `vpc_arn`
- `public_subnet_ids`, `lambda_subnet_ids`, `database_subnet_ids`
- `lambda_security_group_id`, `database_security_group_id`
- `db_subnet_group_name`

### 2. Database Module (`modules/database/`)

**Purpose**: Manages PostgreSQL RDS, RDS Proxy, DynamoDB tables, and secrets.

**Resources**:
- RDS PostgreSQL 14.17 instance
- RDS Proxy (connection pooling for Lambda)
- Secrets Manager secret for database credentials
- DynamoDB tables:
  - `user-sessions` (chatbot conversation state)
  - `user-preferences` (user settings)

**Outputs**:
- `db_endpoint`, `db_proxy_endpoint`
- `db_secret_arn`
- `sessions_table_name`, `preferences_table_name`

### 3. Bastion Module (`modules/bastion/`)

**Purpose**: Provides secure SSM-based access to the private RDS database.

**Resources**:
- EC2 t3.nano instance (Amazon Linux 2023)
- IAM role with `AmazonSSMManagedInstanceCore` policy
- Instance profile for SSM agent

**Access Method**: AWS Systems Manager Session Manager (no SSH keys needed)

**Conditional**: Only created if `ssh_key_name` variable is provided.

### 4. API Gateway Module (`modules/api_gateway/`)

**Purpose**: Creates the HTTP API Gateway for Twilio webhooks and URL shortener.

**Resources**:
- API Gateway HTTP API (v2)
- Stage configuration (default: `v1`)
- CloudWatch Logs for API access logging
- Throttling limits (burst: 100, rate: 50 req/sec)

**Outputs**:
- `api_id`, `execution_arn`, `invoke_url`

### 5. Action Group Handler Module (`modules/action_group_handler/`)

**Purpose**: Lambda function that Bedrock Agent invokes to execute business logic.

**Resources**:
- Lambda function (Python 3.10) with VPC access
- IAM role with permissions for:
  - RDS/RDS Proxy access
  - Secrets Manager (DB credentials)
  - DynamoDB (sessions, preferences)
  - S3 (document/logo upload)
  - CloudWatch Logs, X-Ray tracing

**Action Groups Handled**:
- User Management (create, update, retrieve users)
- Business Management (create, update businesses, upload logos)
- Transaction Management (record income/expenses)
- Document Tools (delegated to Invoice Proxy)

**Outputs**:
- `function_arns`, `function_names`

### 6. Bedrock Agent Module (`modules/bedrock_agent/`)

**Purpose**: Configures the Amazon Bedrock AI agent and its action groups.

**Resources**:
- Bedrock Agent (Claude 3 Haiku model)
- Agent Alias (`LIVE`)
- 5 Action Groups:
  - `user_management`
  - `business_management`
  - `transaction_management`
  - `document_tools` (invoice generation)
  - `user_input` (return control for confirmations)
- Lambda invoke permissions for action groups

**Configuration**:
- Instructions loaded from `src/bedrock_agent_assets/instructions.txt`
- OpenAPI schemas for each action group

**Outputs**:
- `agent_id`, `alias_id`

**Points to take note**:
- Bedrock Agents have a two stage deployment, (DRAFT => Numbered Version (eg. 1, 2, 3 etc)). This causes us to use a walkaround where we disable the agent preparation (`prepare_agent = False`). This is done because the agent preparation is done for each `action_group` which causes unnecessary versions and the Bedrock agents can only point to one version at a time. Terraform cannot coordinate the action of "prepare once after all action groups are created".
- The walkaround chosen is a custom `null_resource`, to call a local aws command `prepare_agent` to prepare the agent and create all the action groups
- The limitation of using `prepare_agent` command is that it returns immediately and doesn't output the **new version number**. This means the `terraform apply` command needs to be run **TWICE**, the first to create/update all the action groups and the second to update the alias to point to the latest version.

### 7. Twilio Handler Module (`modules/twilio_handler/`)

**Purpose**: Entry point for WhatsApp messages from Twilio.

**Resources**:
- Lambda function (receives Twilio webhook)
- API Gateway integration (`POST /v1/webhook`)
- IAM role with permissions for:
  - Bedrock Agent invocation
  - DynamoDB (sessions, confirmation table)
  - Secrets Manager (DB credentials)

**Flow**:
1. Receives WhatsApp message via Twilio webhook
2. Manages conversation state in DynamoDB
3. Invokes Bedrock Agent with user message
4. Handles return control (confirmations)
5. Returns response to Twilio (sends to WhatsApp)

**Outputs**:
- `webhook_url`

### 8. Documents Bucket Module (`modules/documents_bucket/`)

**Purpose**: S3 bucket for storing documents, logos, and generated invoices.

**Resources**:
- S3 bucket with versioning enabled
- Public access blocked
- Bucket policy for Lambda access

**Structure**:
- `/logos/` - Business logos
- `/documents/` - User-uploaded documents
- `/invoices/` - Generated invoices

**Outputs**:
- `bucket_name`, `bucket_arn`

### 9. Confirmation Sessions Module (`modules/confirmation_sessions/`)

**Purpose**: DynamoDB table for storing pending user confirmations (Bedrock return control).

**Resources**:
- DynamoDB table with hash key `session_id`
- IAM policy for Lambda access
- Point-in-time recovery (PITR) enabled in prod

**Outputs**:
- `table_name`, `table_arn`

### 10. Invoice Service Module (`modules/invoice_service/`)

**Purpose**: Containerized service for generating PDF invoices.

**Resources**:
- ECR repository for Docker images
- App Runner service (auto-scaling)
- IAM role for App Runner

**Technology**: FastAPI + ReportLab (PDF generation)

**Outputs**:
- `service_url`, `repository_url`

### 11. Invoice Proxy Module (`modules/invoice_proxy/`)

**Purpose**: Lambda that bridges Bedrock Agent with Invoice Service and document processing.

**Resources**:
- Lambda function with VPC access
- IAM role with permissions for:
  - Invoice Service invocation (HTTP)
  - S3 bucket access (upload/download)
  - DynamoDB (URL mappings)
  - Database access (invoice metadata)

**Functions**:
- Generate invoices (calls Invoice Service) [*can be renamed to Documents Service*]
- Upload invoices to S3
- Create shortened URLs for invoices
- Store invoice records in database

**Outputs**:
- `function_arn`, `function_name`

### 12. URL Shortener Module (`modules/url_shortener/`)

**Purpose**: Shortens long S3 presigned URLs for WhatsApp sharing.

**Resources**:
- Lambda function for URL shortening
- API Gateway (`GET /{shortCode}`)
- CloudWatch Logs

**Flow**:
1. Receive short code in URL
2. Lookup full URL in DynamoDB
3. Generate S3 presigned URL
4. Redirect user to presigned URL

**Outputs**:
- `api_endpoint`, `function_arn`

### 13. URL Shortener Table Module (`modules/url_shortener_table/`)

**Purpose**: DynamoDB table for storing URL mappings.

**Resources**:
- DynamoDB table with hash key `short_code`
- TTL enabled (auto-delete expired URLs)

**Schema**:
- `short_code` (PK): 6-character alphanumeric
- `long_url`: Full S3 object key
- `created_at`: Timestamp
- `expires_at`: TTL attribute

**Outputs**:
- `table_name`, `table_arn`

---

## Getting Started

### Prerequisites

1. **Terraform**: Version >= 1.5.0
   ```bash
   terraform version
   ```

2. **AWS CLI**: Configured with appropriate credentials
   ```bash
   aws configure
   aws sts get-caller-identity
   ```

3. **AWS Permissions**: Your IAM user/role needs permissions to create:
   - VPC, Subnets, Security Groups
   - RDS, DynamoDB, S3
   - Lambda, API Gateway, App Runner
   - Bedrock, Secrets Manager, IAM roles
   - CloudWatch Logs, X-Ray

4. **State Backend**: S3 bucket and DynamoDB table for remote state
   - Bucket: `tala-financial-terraform-state-cl7wvd4u`
   - DynamoDB Table: `terraform-state-lock`
   - Region: `eu-west-1`

### Initial Setup

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd rveth_fin_dev/terraform
   ```

2. **Review and customize variables**:
   ```bash
   # Edit terraform.tfvars with your values
   nano terraform.tfvars
   ```

   Required variables:
   - `aws_region`: AWS region (default: `eu-west-1`)
   - `environment`: Environment name (`dev`, `staging`, `prod`)
   - `project_name`: Project name (default: `tala-financial`)
   - `ssh_key_name`: EC2 key pair name (for bastion, optional)
   - `twilio_account_sid`: Twilio Account SID
   - `twilio_auth_token`: Twilio Auth Token (sensitive)

3. **Initialize Terraform**:
   ```bash
   terraform init
   ```

   This will:
   - Download required providers (AWS, random, archive, null, local)
   - Configure the S3 backend
   - Acquire state lock

4. **Review the plan**:
   ```bash
   terraform plan -out=tfplan
   ```

   Review the proposed changes carefully.

5. **Apply the infrastructure**:
   ```bash
   terraform apply tfplan
   ```

   This typically takes 10-15 minutes for initial deployment.

6. **View outputs**:
   ```bash
   terraform output
   ```

   Important outputs:
   - `api_gateway_url`: Base URL for API Gateway
   - `twilio_webhook_url`: URL to configure in Twilio
   - `bedrock_agent_id`: Agent ID for testing
   - `bastion_public_ip`: IP for bastion host (if created)

---

## How to Modify Resources

### Modifying Existing Resources

#### 1. Update Variables

Most configuration changes can be made through variables:

```bash
# Edit terraform.tfvars
nano terraform.tfvars
```

Example: Scale up the database
```hcl
db_instance_class = "db.t3.small"  # Was db.t3.micro
db_allocated_storage = 50          # Was 20
```

Apply changes:
```bash
terraform plan
terraform apply
```

#### 2. Update Lambda Configuration

To change Lambda settings:

**Memory/Timeout** (in `terraform.tfvars`):
```hcl
lambda_memory_size = 512  # Was 256
lambda_timeout = 60       # Was 30
```

**Environment Variables** (in module):
```hcl
# In modules/action_group_handler/main.tf
resource "aws_lambda_function" "action_group_handler" {
  environment {
    variables = {
      DB_SECRET_ARN       = var.db_secret_arn
      DB_PROXY_ENDPOINT   = var.db_proxy_endpoint
      SESSIONS_TABLE      = var.sessions_table_name
      NEW_VARIABLE        = "new_value"  # Add your variable
    }
  }
}
```

#### 3. Update Security Groups

To modify security group rules:

```hcl
# In modules/networking/main.tf

# Add a new ingress rule to lambda security group
resource "aws_security_group" "lambda" {
  # ... existing configuration ...

  # Add new ingress rule
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/16"]
    description = "HTTPS from VPC"
  }
}
```

#### 4. Update Bedrock Agent Instructions

```bash
# Edit the agent instructions file
nano ../src/bedrock_agent_assets/instructions.txt

# Terraform will detect the change on next plan
terraform plan
terraform apply
```

#### 5. Update RDS Configuration

**Scaling RDS**:
```hcl
# In terraform.tfvars
db_instance_class = "db.t3.medium"
db_multi_az = true  # Enable Multi-AZ
```

**Note**: Some changes (like instance class) may cause downtime.

### Testing Changes

Always follow this workflow:

```bash
# 1. Make changes to .tf files or variables
nano modules/networking/main.tf

# 2. Validate syntax
terraform validate

# 3. Format code
terraform fmt -recursive

# 4. Review plan
terraform plan -out=tfplan

# 5. Apply if changes look good
terraform apply tfplan
```

### Rollback Strategy

If you need to rollback:

**Option 1: Revert code changes**
```bash
git revert <commit-hash>
terraform apply
```

**Option 2: Use state rollback** (dangerous)
```bash
# List state versions
aws s3api list-object-versions --bucket tala-financial-terraform-state-cl7wvd4u \
  --prefix tala-financial/dev/terraform.tfstate

# Download previous version
aws s3api get-object --bucket tala-financial-terraform-state-cl7wvd4u \
  --key tala-financial/dev/terraform.tfstate \
  --version-id <previous-version-id> \
  terraform.tfstate.backup

# Restore (use with extreme caution)
aws s3 cp terraform.tfstate.backup s3://tala-financial-terraform-state-cl7wvd4u/tala-financial/dev/terraform.tfstate
```

---

## How to Add New Resources

### Adding a New Lambda Function

1. **Create the Lambda module directory**:
   ```bash
   mkdir -p modules/my_new_lambda
   cd modules/my_new_lambda
   ```

2. **Create module files**:

   **`main.tf`**:
   ```hcl
   # Package Lambda code
   data "archive_file" "my_lambda" {
     type        = "zip"
     source_dir  = "${path.module}/../../build/lambda/my_lambda"
     output_path = "${path.module}/../../archive/my_lambda.zip"
   }

   # Lambda function
   resource "aws_lambda_function" "my_lambda" {
     filename         = data.archive_file.my_lambda.output_path
     function_name    = "${var.environment}-${var.project_name}-my-lambda"
     role             = aws_iam_role.lambda_role.arn
     handler          = "app.handler"
     runtime          = var.lambda_runtime
     source_code_hash = data.archive_file.my_lambda.output_base64sha256
     timeout          = var.lambda_timeout
     memory_size      = var.lambda_memory_size

     environment {
       variables = {
         ENVIRONMENT = var.environment
       }
     }

     # Add VPC config if needed
     vpc_config {
       subnet_ids         = var.lambda_subnet_ids
       security_group_ids = [var.lambda_security_group_id]
     }
   }

   # IAM role
   resource "aws_iam_role" "lambda_role" {
     name               = "${var.environment}-${var.project_name}-my-lambda-role"
     assume_role_policy = var.lambda_trust_policy_json
   }

   # IAM policy
   resource "aws_iam_role_policy" "lambda_policy" {
     name   = "${var.environment}-${var.project_name}-my-lambda-policy"
     role   = aws_iam_role.lambda_role.id
     policy = var.lambda_permissions_json
   }
   ```

   **`variables.tf`**:
   ```hcl
   variable "environment" {
     description = "Environment name"
     type        = string
   }

   variable "project_name" {
     description = "Project name"
     type        = string
   }

   variable "lambda_runtime" {
     description = "Lambda runtime"
     type        = string
   }

   variable "lambda_timeout" {
     description = "Lambda timeout in seconds"
     type        = number
   }

   variable "lambda_memory_size" {
     description = "Lambda memory size in MB"
     type        = number
   }

   variable "lambda_subnet_ids" {
     description = "VPC subnet IDs for Lambda"
     type        = list(string)
   }

   variable "lambda_security_group_id" {
     description = "Security group ID for Lambda"
     type        = string
   }

   variable "lambda_trust_policy_json" {
     description = "IAM trust policy JSON"
     type        = string
   }

   variable "lambda_permissions_json" {
     description = "IAM permissions policy JSON"
     type        = string
   }
   ```

   **`outputs.tf`**:
   ```hcl
   output "function_arn" {
     description = "ARN of the Lambda function"
     value       = aws_lambda_function.my_lambda.arn
   }

   output "function_name" {
     description = "Name of the Lambda function"
     value       = aws_lambda_function.my_lambda.function_name
   }
   ```

3. **Add IAM policies to root `data.tf`**:
   ```hcl
   # Add to data.tf
   data "aws_iam_policy_document" "my_lambda_trust" {
     statement {
       actions = ["sts:AssumeRole"]
       principals {
         type        = "Service"
         identifiers = ["lambda.amazonaws.com"]
       }
     }
   }

   data "aws_iam_policy_document" "my_lambda_permissions" {
     statement {
       sid = "CloudWatchLogs"
       actions = [
         "logs:CreateLogGroup",
         "logs:CreateLogStream",
         "logs:PutLogEvents"
       ]
       resources = [
         "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/${var.environment}-${var.project_name}-my-lambda:*"
       ]
     }

     # Add more statements for other services (S3, DynamoDB, etc.)
   }
   ```

4. **Add module to root `main.tf`**:
   ```hcl
   module "my_new_lambda" {
     source = "./modules/my_new_lambda"

     environment    = var.environment
     project_name   = var.project_name
     lambda_runtime = var.lambda_runtime
     lambda_timeout = var.lambda_timeout
     lambda_memory_size = var.lambda_memory_size

     lambda_subnet_ids        = module.networking.lambda_subnet_ids
     lambda_security_group_id = module.networking.lambda_security_group_id

     lambda_trust_policy_json = data.aws_iam_policy_document.my_lambda_trust.json
     lambda_permissions_json  = data.aws_iam_policy_document.my_lambda_permissions.json
   }
   ```

5. **Add outputs to root `outputs.tf`**:
   ```hcl
   output "my_lambda_arn" {
     description = "ARN of my new Lambda function"
     value       = module.my_new_lambda.function_arn
   }
   ```

6. **Create Lambda code**:
   ```bash
   mkdir -p ../src/my_lambda
   nano ../src/my_lambda/app.py
   ```

7. **Build and deploy**:
   ```bash
   # Build Lambda package
   ./build.sh  # Or your build script

   # Apply Terraform
   terraform init
   terraform plan
   terraform apply
   ```

### Adding a New DynamoDB Table

1. **Create the table in a module** (or add to existing module):
   ```hcl
   resource "aws_dynamodb_table" "my_table" {
     name         = "${var.environment}-${var.project_name}-my-table"
     billing_mode = "PAY_PER_REQUEST"
     hash_key     = "id"

     attribute {
       name = "id"
       type = "S"
     }

     # Optional: Add GSI
     global_secondary_index {
       name            = "by_timestamp"
       hash_key        = "user_id"
       range_key       = "timestamp"
       projection_type = "ALL"
     }

     attribute {
       name = "user_id"
       type = "S"
     }

     attribute {
       name = "timestamp"
       type = "N"
     }

     # Enable point-in-time recovery for prod
     point_in_time_recovery {
       enabled = var.environment == "prod"
     }

     tags = {
       Name = "${var.environment}-${var.project_name}-my-table"
     }
   }
   ```

2. **Add IAM permissions for Lambda to access table**:
   ```hcl
   # In data.tf, add to lambda permissions policy
   statement {
     sid = "DynamoDBMyTableAccess"
     actions = [
       "dynamodb:GetItem",
       "dynamodb:PutItem",
       "dynamodb:UpdateItem",
       "dynamodb:DeleteItem",
       "dynamodb:Query",
       "dynamodb:Scan"
     ]
     resources = [
       "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-${var.project_name}-my-table",
       "arn:aws:dynamodb:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:table/${var.environment}-${var.project_name}-my-table/index/*"
     ]
   }
   ```

### Adding a New VPC Endpoint

To add more VPC endpoints (e.g., for S3, DynamoDB):

```hcl
# In modules/networking/main.tf

# S3 Gateway Endpoint (no cost)
resource "aws_vpc_endpoint" "s3" {
  count        = var.create_vpc ? 1 : 0
  vpc_id       = local.vpc_id
  service_name = "com.amazonaws.${data.aws_region.current.name}.s3"
  vpc_endpoint_type = "Gateway"

  route_table_ids = [
    aws_route_table.private[0].id,
    aws_route_table.public[0].id
  ]

  tags = {
    Name = "${var.environment}-${var.project_name}-s3-endpoint"
  }
}

# DynamoDB Gateway Endpoint (no cost)
resource "aws_vpc_endpoint" "dynamodb" {
  count        = var.create_vpc ? 1 : 0
  vpc_id       = local.vpc_id
  service_name = "com.amazonaws.${data.aws_region.current.name}.dynamodb"
  vpc_endpoint_type = "Gateway"

  route_table_ids = [
    aws_route_table.private[0].id
  ]

  tags = {
    Name = "${var.environment}-${var.project_name}-dynamodb-endpoint"
  }
}
```

---

## Team Collaboration

### Remote State Management

The infrastructure uses **S3 backend** for state storage and **DynamoDB** for state locking.

**Backend configuration** (in `main.tf`):
```hcl
terraform {
  backend "s3" {
    bucket         = "tala-financial-terraform-state-cl7wvd4u"
    key            = "tala-financial/dev/terraform.tfstate"
    region         = "eu-west-1"
    dynamodb_table = "terraform-state-lock"
    encrypt        = true
  }
}
```

### Collaboration Workflow

#### 1. **Pull Latest Changes**
```bash
git pull origin dev
terraform init  # Refresh state
```

#### 2. **Create Feature Branch**
```bash
git checkout -b feature/add-monitoring
```

#### 3. **Make Changes**
```bash
# Edit Terraform files
nano modules/networking/main.tf

# Format code
terraform fmt -recursive

# Validate
terraform validate
```

#### 4. **Review Plan**
```bash
terraform plan -out=tfplan
```

**Important**: Review plan carefully. State lock prevents concurrent changes.

#### 5. **Apply Changes**
```bash
terraform apply tfplan
```

#### 6. **Commit and Push**
```bash
git add .
git commit -m "feat: add VPC endpoints for SSM connectivity"
git push origin feature/add-monitoring
```

#### 7. **Create Pull Request**
- Open PR in GitHub/GitLab
- Request review from team members
- Include `terraform plan` output in PR description

#### 8. **Merge to Main**
```bash
git checkout dev
git merge feature/add-monitoring
git push origin dev
```

### State Locking

Terraform automatically locks the state during operations. If someone else is running `terraform apply`, you'll see:

```
Error acquiring the state lock
Lock Info:
  ID:        abc123...
  Operation: OperationTypeApply
  Who:       user@hostname
  Created:   2025-10-30 10:00:00 UTC
```

**Resolution**:
- Wait for the other operation to complete
- If lock is stuck (rare), force unlock:
  ```bash
  terraform force-unlock <lock-id>
  ```

### Environment Separation

Each environment has its own state file:

```
s3://tala-financial-terraform-state-cl7wvd4u/
├── tala-financial/dev/terraform.tfstate
├── tala-financial/staging/terraform.tfstate
└── tala-financial/prod/terraform.tfstate
```

To work on a different environment:

```bash
# Change backend key in main.tf
terraform {
  backend "s3" {
    key = "tala-financial/staging/terraform.tfstate"  # Changed from dev
  }
}

# Re-initialize
terraform init -reconfigure
```

Or use **workspaces** (alternative approach):
```bash
terraform workspace new staging
terraform workspace select staging
terraform plan
```

### Code Review Checklist

When reviewing Terraform PRs:

- [ ] `terraform fmt` applied
- [ ] `terraform validate` passes
- [ ] No hardcoded secrets or sensitive data
- [ ] IAM policies follow least privilege principle
- [ ] Security groups are not overly permissive (`0.0.0.0/0`)
- [ ] Resources have proper tags
- [ ] Variables have descriptions and validation
- [ ] Outputs are documented
- [ ] Breaking changes are documented
- [ ] Estimated cost impact considered

---

## Best Practices

### 1. Variable Management

**Use `terraform.tfvars` for environment-specific values**:
```hcl
# terraform.tfvars
environment = "dev"
aws_region  = "eu-west-1"

# Sensitive variables (never commit)
twilio_auth_token = "your-token"  # Use environment variables or Vault
```

**Never commit sensitive values**:
```bash
# Add to .gitignore
*.tfvars
!terraform.tfvars.example
```

**Use variable validation**:
```hcl
variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}
```

### 2. Module Design

**Keep modules focused and reusable**:
- One module = one logical component
- Use clear input/output interfaces
- Document module purpose in README

**Example module structure**:
```
modules/my_module/
├── main.tf       # Resources
├── variables.tf  # Input variables
├── outputs.tf    # Output values
├── versions.tf   # Provider requirements
└── README.md     # Documentation
```

### 3. Resource Naming

**Use consistent naming convention**:
```hcl
# Pattern: {environment}-{project}-{resource-type}
resource "aws_lambda_function" "example" {
  function_name = "${var.environment}-${var.project_name}-my-lambda"
}
```

### 4. Tagging Strategy

**Tag all resources for cost tracking**:
```hcl
provider "aws" {
  default_tags {
    tags = {
      Environment = var.environment
      Project     = var.project_name
      Terraform   = "true"
      ManagedBy   = "Terraform"
      Owner       = "RVETH"
    }
  }
}
```

### 5. State Management

**Never edit state manually**:
```bash
# Use Terraform commands for state management
terraform state list
terraform state show <resource>
terraform state mv <source> <destination>
terraform state rm <resource>
```

**Regularly backup state**:
```bash
terraform state pull > backup-$(date +%Y%m%d).tfstate
```

### 6. Security

**Use Secrets Manager for sensitive data**:
```hcl
# Good
data "aws_secretsmanager_secret_version" "db_creds" {
  secret_id = "prod-db-credentials"
}

# Bad - Never hardcode
variable "db_password" {
  default = "MyPassword123"  # DON'T DO THIS
}
```

**Restrict security groups**:
```hcl
# Good - specific CIDR
ingress {
  from_port   = 22
  to_port     = 22
  protocol    = "tcp"
  cidr_blocks = ["10.0.0.0/16"]
}

# Bad - wide open
ingress {
  cidr_blocks = ["0.0.0.0/0"]  # Only for public services
}
```

### 7. Cost Optimization

**Use appropriate instance sizes**:
- dev: `t3.micro`, `db.t3.micro`
- staging: `t3.small`, `db.t3.small`
- prod: `t3.medium`, `db.t3.medium` (with Multi-AZ)

**Enable Auto Scaling**:
```hcl
# For Lambda
reserved_concurrent_executions = var.environment == "prod" ? 10 : -1

# For RDS
autoscaling_enabled = var.environment == "prod"
```

**Use lifecycle rules for S3**:
```hcl
lifecycle_rule {
  enabled = true
  transition {
    days          = 90
    storage_class = "STANDARD_IA"
  }
}
```

### 8. Monitoring

**Enable CloudWatch Logs**:
```hcl
resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/${aws_lambda_function.example.function_name}"
  retention_in_days = var.log_retention_days
}
```

**Set up alarms for critical resources**:
```hcl
resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  alarm_name          = "${var.environment}-lambda-errors"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 10
  alarm_description   = "Lambda error rate too high"
}
```

---

## Troubleshooting

### Common Issues

#### 1. **State Lock Errors**

**Problem**:
```
Error: Error acquiring the state lock
```

**Solution**:
```bash
# Check who has the lock
aws dynamodb get-item --table-name terraform-state-lock \
  --key '{"LockID":{"S":"tala-financial-terraform-state-cl7wvd4u/tala-financial/dev/terraform.tfstate-md5"}}'

# If safe to do so, force unlock
terraform force-unlock <lock-id>
```

#### 2. **Provider Version Conflicts**

**Problem**:
```
Error: Failed to query available provider packages
```

**Solution**:
```bash
# Delete .terraform directory
rm -rf .terraform .terraform.lock.hcl

# Re-initialize
terraform init -upgrade
```

#### 3. **Lambda VPC Timeout**

**Problem**:
Lambda functions timeout when accessing external services.

**Cause**: Lambda in VPC needs NAT Gateway for internet access.

**Solution**:
Verify NAT Gateway exists and route table is configured:
```bash
aws ec2 describe-nat-gateways --region eu-west-1
aws ec2 describe-route-tables --region eu-west-1
```

#### 4. **RDS Connection Refused**

**Problem**:
Lambda can't connect to RDS.

**Cause**: Security group rules or incorrect endpoint.

**Solution**:
```bash
# Check security group rules
aws ec2 describe-security-groups --group-ids <db-sg-id>

# Verify RDS endpoint
aws rds describe-db-instances --db-instance-identifier dev-tala-financial-db

# Test from bastion
psql -h <rds-endpoint> -U adminuser -d dev_tala_financial_db
```

#### 5. **SSM Connection Failed**

**Problem**:
```
TargetNotConnected: i-xxxxx is not connected
```

**Cause**: SSM agent not running or no VPC endpoints.

**Solution**:
Check SSM agent status:
```bash
aws ssm describe-instance-information --region eu-west-1

# Verify VPC endpoints exist
aws ec2 describe-vpc-endpoints --region eu-west-1 \
  --filters "Name=service-name,Values=com.amazonaws.eu-west-1.ssm*"
```

If missing, apply the networking module changes (VPC endpoints should exist after recent update).

#### 6. **Terraform Plan Shows Unwanted Changes**

**Problem**:
`terraform plan` shows changes you didn't make.

**Cause**: Manual changes via AWS Console or drift.

**Solution**:
```bash
# Detect drift
terraform plan -refresh=true

# Import manually created resources
terraform import <resource_type>.<name> <resource_id>

# Or refresh state to match reality
terraform apply -refresh-only
```

#### 7. **Module Not Found**

**Problem**:
```
Error: Module not installed
```

**Solution**:
```bash
terraform init
terraform get -update
```

#### 8. **Invalid Backend Configuration**

**Problem**:
```
Error: Backend initialization required
```

**Solution**:
```bash
terraform init -reconfigure
```

### Debug Mode

Enable debug logging:
```bash
export TF_LOG=DEBUG
export TF_LOG_PATH=terraform-debug.log
terraform plan
```

Levels: `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`

### Getting Help

1. **Check Terraform docs**: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
2. **AWS service limits**: Check if you've hit account limits
3. **Review CloudWatch Logs**: Check Lambda, API Gateway logs
4. **State inspection**:
   ```bash
   terraform show
   terraform state list
   terraform state show <resource>
   ```

---

## Additional Resources

- **Terraform Documentation**: https://developer.hashicorp.com/terraform/docs
- **AWS Provider Docs**: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- **Terraform Best Practices**: https://www.terraform-best-practices.com/
- **Database Guide**: See `DATABASE_DEV_GUIDE.md`
- **Project README**: See `../README.md`

---

## Maintenance Tasks

### Regular Maintenance

**Weekly**:
- Review CloudWatch metrics and logs
- Check for unused resources
- Monitor AWS costs

**Monthly**:
- Update Terraform providers: `terraform init -upgrade`
- Review security group rules
- Rotate database credentials
- Review IAM policies

**Quarterly**:
- Update Lambda runtimes
- Review and optimize costs
- Update documentation
- Security audit

### Cleanup

**Remove unused resources**:
```bash
# Destroy specific resource
terraform destroy -target=module.bastion

# Destroy everything (be careful!)
terraform destroy
```

**Clean up old Lambda versions**:
```bash
aws lambda list-versions-by-function --function-name dev-tala-financial-my-lambda
aws lambda delete-function --function-name <name> --qualifier <version>
```

---

## Conclusion

This infrastructure guide provides a comprehensive overview of the Tala Financial Assistant's AWS infrastructure. Follow the best practices outlined here, and don't hesitate to reach out to the team for questions or clarifications.

For database-specific operations, refer to the **DATABASE_DEV_GUIDE.md**.
