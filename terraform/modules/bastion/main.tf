data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-kernel-6.1-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}

# --- IAM Role and Profile for SSM Access ---
resource "aws_iam_role" "ssm_role" {
  name = "${var.environment}-${var.project_name}-bastion-ssm-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Action    = "sts:AssumeRole",
      Effect    = "Allow",
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm_managed_policy" {
  role       = aws_iam_role.ssm_role.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ssm_profile" {
  name = "${var.environment}-${var.project_name}-bastion-ssm-profile"
  role = aws_iam_role.ssm_role.name
}

# --- The EC2 Instance for the Bastion Host ---
resource "aws_instance" "bastion" {
  ami           = data.aws_ami.amazon_linux_2023.id
  instance_type = "t3.nano" # Small and cheap

  subnet_id                   = var.public_subnet_id
  associate_public_ip_address = true # Needed to talk to SSM endpoints via IGW

  # This instance does NOT need a security group with open ports.
  # The Lambda SG is attached so it can initiate connections TO the database.
  vpc_security_group_ids = [var.lambda_security_group_id]

  iam_instance_profile = aws_iam_instance_profile.ssm_profile.name

  tags = {
    Name = "${var.environment}-${var.project_name}-bastion-host"
  }
}