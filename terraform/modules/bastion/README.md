# Bastion Host Module

This Terraform module creates a bastion host (also known as a jump box) on an EC2 instance. Its creation is conditional; it will only be provisioned if the `ssh_key_name` variable is provided in the root configuration.

## Purpose

The primary purpose of the bastion host is to provide secure, controlled access to private resources within the VPC, such as the RDS database instance. Instead of exposing the database directly to the internet, administrators can SSH into the bastion host and then connect to the database from there.

This follows security best practices by minimizing the attack surface of the infrastructure.

## Resources Created

-   **EC2 Instance (`aws_instance.bastion`):** A small `t3.nano` instance running the latest Amazon Linux 2023 AMI. It is placed in a public subnet and assigned a public IP address.
-   **Security Group (`aws_security_group.bastion`):** A dedicated security group for the bastion host that allows inbound SSH traffic (port 22) only from the IP address(es) specified in the `allowed_ssh_cidr` variable.
-   **AMI Data Source (`data.aws_ami.amazon_linux_2023`):** This data source automatically finds the most recent Amazon Linux 2023 AMI, ensuring the bastion is always launched with an up-to-date image.

## Inputs

| Name                 | Description                                                      |
| -------------------- | ---------------------------------------------------------------- |
| `environment`        | The deployment environment.                                      |
| `project_name`       | The name of the project.                                         |
| `vpc_id`             | The ID of the VPC to deploy the bastion into.                    |
| `public_subnet_id`   | The ID of a public subnet for the bastion host.                  |
| `allowed_ssh_cidr`   | The CIDR block of your IP address to allow SSH access from.      |
| `ssh_key_name`       | The name of the EC2 key pair to use for SSH access.              |

## Outputs

| Name                | Description                                      |
| ------------------- | ------------------------------------------------ |
| `public_ip`         | The public IP address of the bastion host.       |
| `security_group_id` | The ID of the bastion host's security group.     |
