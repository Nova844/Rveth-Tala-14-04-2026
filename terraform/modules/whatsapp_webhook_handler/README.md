# Twilio Handler Module

This Terraform module creates the public-facing ingress point for the application. It consists of an AWS Lambda function that is responsible for handling incoming webhooks from Twilio.

## Purpose

When a user sends a WhatsApp message to the designated Twilio number, Twilio sends a request to a URL we provide. This module sets up the infrastructure to receive and process that request.

Its primary responsibilities are:

1.  Provide a stable endpoint for Twilio to send webhooks to.
2.  Receive the user's message and sender information.
3.  Invoke the Bedrock Agent to process the message and generate a response.
4.  Return the agent's response to Twilio in the required TwiML format.

## Resources Created

-   **AWS Lambda Function (`aws_lambda_function.twilio_webhook_handler`):** The function that contains the Python logic to process Twilio webhooks and interact with the Bedrock Agent.
-   **IAM Role and Policy (`aws_iam_role.twilio_handler_role`):** A dedicated IAM role with permissions for the Lambda to write logs to CloudWatch and, most importantly, to invoke the Bedrock Agent.
-   **API Gateway Integration and Route (`aws_apigatewayv2_integration.twilio_webhook`, `aws_apigatewayv2_route.twilio_webhook`):** These resources connect the API Gateway to the Lambda function, creating a `POST /webhook` route that triggers the function.
-   **Lambda Permission (`aws_lambda_permission.api_gateway_invoke_twilio`):** Grants the API Gateway service permission to invoke this Lambda function.
-   **Archive File (`data.archive_file.twilio_webhook_handler`):** Packages the Python source code from `/src/twilio_webhook_handler` into a `.zip` file for deployment.

## Inputs

| Name                        | Description                                          |
| --------------------------- | ---------------------------------------------------- |
| `environment`               | The deployment environment (e.g., dev, prod).        |
| `project_name`              | The name of the project.                             |
| `lambda_runtime`            | The runtime for the Lambda functions.                |
| `lambda_timeout`            | The timeout for the Lambda functions in seconds.     |
| `lambda_memory_size`        | The memory size for the Lambda functions in MB.      |
| `vpc_id`                    | The ID of the VPC to deploy the functions into.      |
| `lambda_subnet_ids`         | A list of subnet IDs for the Lambda functions.       |
| `lambda_security_group_id`  | The ID of the security group to attach to the functions.|
| `twilio_trust_policy_json`  | The JSON for the Twilio IAM role trust policy.       |
| `twilio_permissions_json`   | The JSON for the Twilio IAM role permissions policy. |
| `api_gateway_id`            | The ID of the API Gateway.                           |
| `api_gateway_stage_name`    | The name of the API Gateway stage.                   |
| `api_gateway_execution_arn` | The execution ARN of the API Gateway.                |
| `bedrock_agent_id`          | The ID of the Bedrock agent.                         |
| `bedrock_agent_alias_id`    | The alias ID of the Bedrock agent.                   |
| `sessions_table_name`       | The name of the DynamoDB sessions table.             |

## Outputs

This module does not produce any outputs.
