# RVETH Financial Assistant ("Tala")

This repository contains the source code and infrastructure for "Tala," an AI-powered financial assistant designed to help African MSME, Digital Nomads, Self employed manage their finances through a simple WhatsApp interface.

## Overview

Tala is built on a serverless architecture using Amazon Web Services (AWS) and is powered by Amazon Bedrock. Users interact with Tala by sending messages to a  WhatsApp Business number. The assistant can understand natural language requests to perform tasks like logging sales, creating receipts, and (in the future) managing inventory and providing financial summaries.

### Core Technologies

-   **AI:** Amazon Bedrock (Anthropic Claude 3 Haiku)
-   **Backend:** Python, AWS Lambda
-   **Database:** Amazon RDS (PostgreSQL) for core data, Amazon DynamoDB for session management.
-   **API:** Amazon API Gateway
-   **Messaging:** WhatsApp Cloud API
-   **Infrastructure as Code:** Terraform

## Directory Structure

-   **`.vscode/`**: Contains workspace settings for Visual Studio Code.
-   **`database/`**: Contains SQL schema files for reference.
-   **`lambdas/`**: Contains additional, standalone Lambda functions (e.g., for generating invoices).
-   **`src/`**: The main Python application source code.
    -   `action_group_handler/`: The Lambda function that contains the business logic (tools) for the Bedrock agent.
    -   `bedrock_agent_assets/`: Contains the core instructions and persona definition for the AI agent.
    -   `common/`: Shared Python code, including database models and connection handlers.
    -   `twilio_webhook_handler/`: The Lambda function that serves as the public entry point for Whatsapp webhooks.
-   **`terraform/`**: All the Terraform code for defining and provisioning the AWS infrastructure.
-   **`tests/`**: Contains unit and integration tests for the application.

## How It Works

1.  A user sends a WhatsApp message to the designated Whatsapp phone number.
2.  Whatsapp forwards the message to the Amazon API Gateway endpoint.
3.  The API Gateway triggers the `twilio_webhook_handler` Lambda function.
4.  This function invokes the Amazon Bedrock agent ("Tala") with the user's message, maintaining the conversation using a session ID based on the user's phone number.
5.  The Bedrock agent processes the request based on its instructions. If it needs to perform an action (e.g., save a sale), it calls its configured Action Group.
6.  The Action Group invocation triggers the `action_group_handler` Lambda, which executes the necessary business logic (e.g., writing to the RDS database).
7.  The agent receives the result from the action, formulates a user-friendly response, and returns it.
8.  The `twilio_webhook_handler` receives the agent's response and sends it back to the user on WhatsApp via the Whatsapp Cloud API.
