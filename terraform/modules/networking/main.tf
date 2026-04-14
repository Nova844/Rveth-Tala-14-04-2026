# Use a data source to get a list of available Availability Zones in the region
data "aws_availability_zones" "available" {
  state = "available"
}

# Get the current AWS region
data "aws_region" "current" {}

data "aws_vpc" "existing" {
  count = var.create_vpc ? 0 : 1
  id    = var.existing_vpc_id
}

data "aws_subnets" "existing_private" {
  count = var.create_vpc ? 0 : 1

  filter {
    name   = "vpc-id"
    values = [var.existing_vpc_id]
  }

  tags = {
    Type = "private" # Assumes existing subnets are tagged
  }
}

data "aws_subnets" "existing_database" {
  count = var.create_vpc ? 0 : 1

  filter {
    name   = "vpc-id"
    values = [var.existing_vpc_id]
  }

  tags = {
    Type = "database" # Assumes existing subnets are tagged
  }
}

# =====================================================
# VPC
# =====================================================
resource "aws_vpc" "main" {
  count      = var.create_vpc ? 1 : 0
  cidr_block = var.vpc_cidr

  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "${var.environment}-${var.project_name}-vpc"
  }
}

# Use a local variable to simplify referencing the VPC ID, whether it's new or existing
locals {
  vpc_id = var.create_vpc ? aws_vpc.main[0].id : var.existing_vpc_id

  lambda_subnet_ids = var.create_vpc ? aws_subnet.lambda[*].id : (
    length(var.existing_lambda_subnet_ids) > 0 ? var.existing_lambda_subnet_ids : data.aws_subnets.existing_private[0].ids
  )

  database_subnet_ids = var.create_vpc ? aws_subnet.database[*].id : (
    length(var.existing_database_subnet_ids) > 0 ? var.existing_database_subnet_ids : data.aws_subnets.existing_database[0].ids
  )
}

# =====================================================
# Subnets
# =====================================================
# Public Subnets (for things like a NAT Gateway)
resource "aws_subnet" "public" {
  count                   = var.create_vpc ? 2 : 0 # Create 2 subnets for high availability
  vpc_id                  = local.vpc_id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name = "${var.environment}-${var.project_name}-public-subnet-${count.index + 1}"
  }
}

# Lambda/App Subnets (private)
resource "aws_subnet" "lambda" {
  count             = var.create_vpc ? 2 : 0
  vpc_id            = local.vpc_id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 2) # Offset index to avoid IP overlap
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "${var.environment}-${var.project_name}-lambda-subnet-${count.index + 1}"
  }
}

# Database Subnets (private, isolated)
resource "aws_subnet" "database" {
  count             = var.create_vpc ? 2 : 0
  vpc_id            = local.vpc_id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 4) # Further offset index
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "${var.environment}-${var.project_name}-database-subnet-${count.index + 1}"
  }
}

resource "aws_db_subnet_group" "main" {
  count      = var.create_vpc ? 1 : 0
  name       = "${var.environment}-${var.project_name}-db-subnet-group"
  subnet_ids = aws_subnet.database[*].id

  tags = {
    Name = "${var.environment}-${var.project_name}-db-subnet-group"
  }
}

# =====================================================
# Internet & NAT Gateways
# =====================================================
resource "aws_internet_gateway" "main" {
  count  = var.create_vpc ? 1 : 0
  vpc_id = local.vpc_id

  tags = {
    Name = "${var.environment}-${var.project_name}-igw"
  }
}

resource "aws_eip" "nat" {
  count      = var.create_vpc ? 1 : 0
  domain     = "vpc"
  depends_on = [aws_internet_gateway.main]
}

resource "aws_nat_gateway" "main" {
  count         = var.create_vpc ? 1 : 0
  allocation_id = aws_eip.nat[0].id
  subnet_id     = aws_subnet.public[0].id # Place NAT in the first public subnet

  tags = {
    Name = "${var.environment}-${var.project_name}-nat-gateway"
  }
  depends_on = [aws_internet_gateway.main]
}

# =====================================================
# Routing
# =====================================================
# Public Route Table (traffic to Internet Gateway)
resource "aws_route_table" "public" {
  count  = var.create_vpc ? 1 : 0
  vpc_id = local.vpc_id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main[0].id
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-public-rt"
  }
}

resource "aws_route_table_association" "public" {
  count          = var.create_vpc ? 2 : 0
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public[0].id
}

# Private Route Table (traffic to NAT Gateway)
resource "aws_route_table" "private" {
  count  = var.create_vpc ? 1 : 0
  vpc_id = local.vpc_id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main[0].id
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-private-rt"
  }
}

resource "aws_route_table_association" "lambda" {
  count          = var.create_vpc ? 2 : 0
  subnet_id      = aws_subnet.lambda[count.index].id
  route_table_id = aws_route_table.private[0].id
}

resource "aws_route_table_association" "database" {
  count          = var.create_vpc ? 2 : 0
  subnet_id      = aws_subnet.database[count.index].id
  route_table_id = aws_route_table.private[0].id
}

# =====================================================
# Security Groups
# =====================================================
resource "aws_security_group" "lambda" {
  # Note: No count here. We need a reference for this even if using an existing VPC.
  # We will control its creation/lookup in a more advanced way if needed, but for now, create it.
  name        = "${var.environment}-${var.project_name}-lambda-sg"
  description = "Security group for Lambda functions"
  vpc_id      = local.vpc_id

  # Allow all outbound traffic
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-lambda-sg"
  }
}

resource "aws_security_group" "database" {
  name        = "${var.environment}-${var.project_name}-database-sg"
  description = "Security group for the RDS database"
  vpc_id      = local.vpc_id

  # Only allow inbound traffic from the Lambda SG on the PostgreSQL port
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.lambda.id]
  }

  # Allow all outbound traffic (can be restricted further if needed)
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-database-sg"
  }
}

# =====================================================
# VPC Endpoints for SSM (required for bastion connectivity)
# =====================================================
# Security group for VPC endpoints
resource "aws_security_group" "vpc_endpoints" {
  count       = var.create_vpc ? 1 : 0
  name        = "${var.environment}-${var.project_name}-vpc-endpoints-sg"
  description = "Security group for VPC endpoints"
  vpc_id      = local.vpc_id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.environment}-${var.project_name}-vpc-endpoints-sg"
  }
}

resource "aws_vpc_endpoint" "ssm" {
  count             = var.create_vpc ? 1 : 0
  vpc_id            = local.vpc_id
  service_name      = "com.amazonaws.${data.aws_region.current.name}.ssm"
  vpc_endpoint_type = "Interface"

  security_group_ids  = [aws_security_group.vpc_endpoints[0].id]
  subnet_ids          = aws_subnet.public[*].id
  private_dns_enabled = true

  tags = {
    Name = "${var.environment}-${var.project_name}-ssm-endpoint"
  }
}

resource "aws_vpc_endpoint" "ssmmessages" {
  count             = var.create_vpc ? 1 : 0
  vpc_id            = local.vpc_id
  service_name      = "com.amazonaws.${data.aws_region.current.name}.ssmmessages"
  vpc_endpoint_type = "Interface"

  security_group_ids  = [aws_security_group.vpc_endpoints[0].id]
  subnet_ids          = aws_subnet.public[*].id
  private_dns_enabled = true

  tags = {
    Name = "${var.environment}-${var.project_name}-ssmmessages-endpoint"
  }
}

resource "aws_vpc_endpoint" "ec2messages" {
  count             = var.create_vpc ? 1 : 0
  vpc_id            = local.vpc_id
  service_name      = "com.amazonaws.${data.aws_region.current.name}.ec2messages"
  vpc_endpoint_type = "Interface"

  security_group_ids  = [aws_security_group.vpc_endpoints[0].id]
  subnet_ids          = aws_subnet.public[*].id
  private_dns_enabled = true

  tags = {
    Name = "${var.environment}-${var.project_name}-ec2messages-endpoint"
  }
}