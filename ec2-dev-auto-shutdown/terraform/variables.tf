
variable "project_name" {
  description = "Project name"
  type        = string
  default     = "ec2-auto-shutdown"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "dev"
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
}

variable "auto_shutdown" {
  description = "Enable automatic shutdown eligibility"
  type        = string
  default     = "true"
}

