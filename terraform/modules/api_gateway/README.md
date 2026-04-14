# API Gateway Module

This Terraform module provisions an Amazon API Gateway (HTTP API), which acts as the primary public entry point for the application.

## Purpose

The API Gateway is responsible for receiving incoming web requests and routing them to the appropriate backend service. In this project, its main role is to expose a public webhook endpoint that Twilio can call when a user sends a message.

It provides a secure, scalable, and managed front door for our Lambda functions, handling concerns like request routing, throttling, and logging.

## Resources Created

-   **API Gateway (`aws_apigatewayv2_api.main`):** The core HTTP API resource.
-   **API Gateway Stage (`aws_apigatewayv2_stage.main`):** A deployment stage for the API (e.g., `v1`), which includes settings for auto-deployment, throttling, and logging.
-   **CloudWatch Log Group (`aws_cloudwatch_log_group.api_logs`):** A dedicated log group for capturing detailed access logs from the API Gateway, which is invaluable for debugging.

## Inputs

| Name                     | Description                                          |
| ------------------------ | ---------------------------------------------------- |
| `environment`            | The deployment environment (e.g., dev, prod).        |
| `project_name`           | The name of the project.                             |
| `stage_name`             | The name of the deployment stage (e.g., v1, prod).   |
| `enable_logging`         | Flag to enable detailed access logging for the API.  |
| `enable_xray_tracing`    | Flag to enable AWS X-Ray tracing for the API.        |
| `throttle_burst_limit`   | The burst limit for API throttling.                  |
| `throttle_rate_limit`    | The steady-state rate limit for API throttling.      |

## Outputs

| Name            | Description                                                    |
| --------------- | -------------------------------------------------------------- |
| `api_id`        | The ID of the API Gateway.                                     |
| `invoke_url`    | The base URL for invoking the API.                             |
| `execution_arn` | The ARN for executing the API. Used for Lambda permissions.    |
