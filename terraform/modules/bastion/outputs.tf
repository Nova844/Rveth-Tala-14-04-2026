output "public_ip" {
  description = "The public IP address of the bastion host."
  value       = aws_instance.bastion.public_ip
}

output "instance_id" {
  description = "The ID of the bastion host EC2 instance."
  value       = aws_instance.bastion.id

}