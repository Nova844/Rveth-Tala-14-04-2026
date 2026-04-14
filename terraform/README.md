# Terraform Infrastructure

This directory contains all the Terraform code for provisioning the cloud infrastructure for the RVETH Financial Assistant application on AWS.

## Overview

The infrastructure is designed to be modular, scalable, and secure. It leverages AWS services to create a robust environment for a conversational AI assistant. The core components are:

-   **Amazon Bedrock:** To host the AI agent "Tala".
-   **AWS Lambda:** To run the application logic for the Twilio webhook and the agent's action groups.
-   **Amazon RDS (PostgreSQL):** To store core business data.
-   **Amazon DynamoDB:** For session and preference management.
-   **Amazon API Gateway:** To provide a public endpoint for the Twilio service.
-   **Amazon VPC:** To create a secure, isolated network for all resources.

## File Structure

-   `main.tf`: The root configuration file that assembles all the modules.
-   `variables.tf`: Defines all the input variables for the root module.
-   `terraform.tfvars`: Contains the specific values for the variables for a given deployment (e.g., `dev` environment).
-   `data.tf`: Contains data sources, primarily for defining IAM policy documents in a clean way.
-   `outputs.tf`: Defines the outputs from the root module, such as the API Gateway URL and the bastion host IP address.
-   `modules/`: A directory containing reusable Terraform modules for each logical component of the infrastructure.

## Modules

-   **`action_group_handler`**: Creates the Lambda function that the Bedrock agent invokes to perform its tools (e.g., database operations).
-   **`api_gateway`**: Provisions the public-facing HTTP API Gateway.
-   **`bastion`**: Sets up a secure bastion host (jump box) for administrative access to the database.
-   **`bedrock_agent`**: Defines the AI agent, its instructions, and its connection to the action group.
-   **`database`**: Provisions the PostgreSQL RDS instance and DynamoDB tables.
-   **`networking`**: Creates the VPC, subnets, security groups, and all other networking resources.
-   **`twilio_handler`**: Creates the Lambda function that acts as the ingress point for Twilio webhooks.

## Deployment

To deploy the infrastructure, navigate to this directory and run:

```bash
terraform init
terraform apply
```

To destroy the infrastructure, run:

```bash
terraform destroy
```
