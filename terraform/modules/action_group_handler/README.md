# Action Group Handler Module

This Terraform module is responsible for creating the primary AWS Lambda function that serves as the "tool" or "action group" for the Bedrock agent. When the agent needs to perform a real-world action (like accessing the database), it invokes this function.

## Purpose

The `action_group_handler` is the core business logic layer of the AI assistant. It receives requests from the Bedrock agent to perform specific tasks that require backend access, such as:

-   Querying the database for user or business information.
-   Saving new data, like a new sale or customer.
-   Updating existing records.

The function is placed within the project's VPC to ensure it has secure access to the RDS database.

## Resources Created

-   **AWS Lambda Function (`aws_lambda_function.action_group_handler`):** The main function that contains the Python business logic. It is configured with the necessary environment variables to connect to the database.
-   **IAM Role and Policy (`aws_iam_role.lambda_exec_role`):** A dedicated IAM role with precisely scoped permissions for the Lambda function. This includes access to CloudWatch for logging, the RDS database (via the secret ARN), and VPC networking interfaces.
-   **Archive File (`data.archive_file.action_group_handler`):** This data source packages the Python source code from `/src/action_group_handler` into a `.zip` file for deployment to Lambda.

## Inputs

| Name                        | Description                                                      | Type           | Default      |
| --------------------------- | ---------------------------------------------------------------- | -------------- | ------------ |
| `environment`               | The deployment environment (e.g., dev, prod).                    | `string`       | -            |
| `project_name`              | The name of the project.                                         | `string`       | -            |
| `lambda_runtime`            | The runtime for the Lambda functions.                            | `string`       | `python3.11` |
| `lambda_timeout`            | The timeout for the Lambda functions in seconds.                 | `number`       | `30`         |
| `lambda_memory_size`        | The memory size for the Lambda functions in MB.                  | `number`       | `256`        |
| `vpc_id`                    | The ID of the VPC to deploy the functions into.                  | `string`       | -            |
| `lambda_subnet_ids`         | A list of subnet IDs for the Lambda functions.                   | `list(string)` | -            |
| `lambda_security_group_id`  | The ID of the security group to attach to the functions.         | `string`       | -            |
| `lambda_trust_policy_json`  | The JSON for the Lambda IAM role trust policy.                   | `string`       | -            |
| `lambda_permissions_json`   | The JSON for the Lambda IAM role permissions policy.             | `string`       | -            |
| `db_secret_arn`             | The ARN of the secret containing the database credentials.       | `string`       | -            |
| `sessions_table_name`       | The name of the DynamoDB sessions table.                         | `string`       | -            |
| `preferences_table_name`    | The name of the DynamoDB preferences table.                      | `string`       | -            |
| `api_gateway_id`            | The ID of the API Gateway.                                       | `string`       | -            |
| `api_gateway_stage_name`    | The name of the API Gateway stage.                               | `string`       | -            |
| `api_gateway_execution_arn` | The execution ARN of the API Gateway.                            | `string`       | -            |

## Outputs

| Name             | Description                                    |
| ---------------- | ---------------------------------------------- |
| `function_arns`  | A map of the created Lambda function ARNs.     |
| `function_names` | A map of the created Lambda function names.    |
