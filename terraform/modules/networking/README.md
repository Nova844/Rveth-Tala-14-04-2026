# Networking Module

This Terraform module lays the foundational network infrastructure for the entire application within a Virtual Private Cloud (VPC).

## Purpose

The networking module is responsible for creating a secure and isolated network environment. It follows best practices by segmenting resources into different subnets based on their function and security requirements. This ensures, for example, that the database is not directly exposed to the internet.

## Resources Created

-   **VPC (`aws_vpc.main`):** The main virtual private cloud for the project.
-   **Subnets (`aws_subnet.*`):**
    -   **Public Subnets:** For resources that need direct internet access, like the NAT Gateway.
    -   **Lambda/App Subnets (Private):** For the application's Lambda functions. They can initiate outbound connections to the internet via the NAT Gateway but cannot be reached directly from the internet.
    -   **Database Subnets (Private/Isolated):** For the RDS database instance, providing an extra layer of network isolation.
-   **Gateways:**
    -   **Internet Gateway (`aws_internet_gateway.main`):** Allows communication between the VPC and the internet.
    -   **NAT Gateway (`aws_nat_gateway.main`):** Enables instances in private subnets to connect to the internet or other AWS services, but prevents the internet from initiating a connection with those instances.
-   **Route Tables:** Manages traffic routing. A public route table directs traffic to the Internet Gateway, while a private route table directs traffic to the NAT Gateway.
-   **Security Groups:**
    -   **Lambda Security Group (`aws_security_group.lambda`):** A firewall for the Lambda functions.
    -   **Database Security Group (`aws_security_group.database`):** A firewall for the database, configured to only allow inbound traffic from the Lambda security group on the PostgreSQL port (5432).

## Inputs

| Name              | Description                                                    |
| ----------------- | -------------------------------------------------------------- |
| `environment`     | The deployment environment (e.g., dev, prod).                  |
| `project_name`    | The name of the project.                                       |
| `aws_region`      | The AWS region to deploy resources in.                         |
| `aws_account_id`  | The AWS account ID where resources will be deployed.           |
| `create_vpc`      | A boolean flag to control whether a new VPC is created.        |
| `vpc_cidr`        | The CIDR block for the new VPC. Required if create_vpc is true.|
| `existing_vpc_id` | The ID of an existing VPC to use. Required if create_vpc is false.|

## Outputs

| Name                         | Description                                          |
| ---------------------------- | ---------------------------------------------------- |
| `vpc_id`                     | The ID of the VPC.                                   |
| `vpc_arn`                    | The ARN of the VPC.                                  |
| `lambda_subnet_ids`          | A list of the private subnet IDs for Lambda functions. |
| `database_subnet_ids`        | A list of the private subnet IDs for the database.   |
| `lambda_security_group_id`   | The ID of the security group for Lambda functions.   |
| `database_security_group_id` | The ID of the security group for the database.       |
| `db_subnet_group_name`       | The name of the DB Subnet Group.                     |
| `public_subnet_ids`          | A list of the public subnet IDs.                     |
