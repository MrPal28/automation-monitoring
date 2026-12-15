variable "project_name" { type = string }
variable "instance_type" { type = string }
variable "environment" { type = string }
variable "auto_shutdown" { type = string }
variable "subnet_id" { type = string }
variable "security_group_id" { type = string }
variable "instance_profile_name" { type = string }
variable "ec2_ami" {
    type = string
    description = "AMI ID for the EC2 instance"
}
