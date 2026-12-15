variable "aws_region" {
  type    = string
  default = "ap-south-1"
}
variable "project_name" { type = string }
variable "instance_type" { type = string }
variable "environment" { type = string }
variable "auto_shutdown" { type = string }
variable "ami" {
  type        = string
  description = "AMI ID for the EC2 instance"
}
