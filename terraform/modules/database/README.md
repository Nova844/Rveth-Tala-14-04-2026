# Database Module

This Terraform module is responsible for provisioning the data persistence layer for the application. It sets up both a relational database (PostgreSQL) for core business data and NoSQL tables (DynamoDB) for session and preference management.

## Purpose

The database module provides the stateful backend for the financial assistant. 

-   The **PostgreSQL RDS instance** is intended to store structured, relational data such as users, businesses, invoices, and transactions.
-   The **DynamoDB tables** are used for data that requires high-speed, low-latency access, such as session state and user-specific settings, which are common in chatbot applications.

## Resources Created

-   **RDS DB Instance (`aws_db_instance.main`):** A PostgreSQL database instance. It is configured with a specific instance class, storage size, and backup retention policy.
-   **Secrets Manager Secret (`aws_secretsmanager_secret.db_credentials`):** A secret to securely store the database credentials. The password is automatically generated using the `random_password` resource.
-   **DynamoDB Table (`aws_dynamodb_table.sessions`):** A NoSQL table to store user session data, using the session ID as the primary key.
-   **DynamoDB Table (`aws_dynamodb_table.preferences`):** A NoSQL table to store user preferences, using the user ID as the primary key.

## Inputs

| Name                         | Description                                                  |
| ---------------------------- | ------------------------------------------------------------ |
| `environment`                | The deployment environment (e.g., dev, prod).                |
| `project_name`               | The name of the project.                                     |
| `aws_region`                 | The AWS region where resources are deployed.                 |
| `aws_account_id`             | The AWS Account ID.                                          |
| `db_subnet_group_name`       | The name of the DB Subnet Group to use.                      |
| `vpc_id`                     | The ID of the VPC to deploy the database into.               |
| `database_subnet_ids`        | A list of subnet IDs for the database.                       |
| `database_security_group_id` | The ID of the security group to attach to the database.      |
| `db_instance_class`          | The instance class for the RDS database.                     |
| `db_allocated_storage`       | The initial allocated storage for the database in GB.        |
| `db_backup_retention_days`   | Number of days to retain backups.                            |
| `db_multi_az`                | Flag to specify if the database should be multi-AZ.          |
| `db_deletion_protection`     | Flag to protect the database from accidental deletion.       |

## Outputs

| Name                     | Description                                                              |
| ------------------------ | ------------------------------------------------------------------------ |
| `db_endpoint`            | The endpoint address of the RDS instance.                                |
| `db_secret_arn`          | The ARN of the secret containing the database credentials.             |
| `db_instance_arn`        | The ARN of the RDS database instance. Used for IAM policies.           |
| `db_cluster_arn`         | The ARN of the RDS database instance (named for policy compatibility). |
| `sessions_table_name`    | The name of the DynamoDB sessions table.                                 |
| `preferences_table_name` | The name of the DynamoDB preferences table.                              |
