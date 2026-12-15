# data "aws_ami" "amazon_linux" {
#   most_recent = true
#   owners = ["amazon"]
#   filter { 
#     name = "name"
#    values = ["al2023-ami-2023.*-x86_64"] 
#    }
#   filter { 
#     name = "architecture" 
#   values = ["x86_64"] 
#   }
#   filter { 
#     name = "virtualization-type" 
#   values = ["hvm"] 
#   }
# }
resource "aws_instance" "dev_server" {
  ami = var.ec2_ami
  instance_type = var.instance_type
  subnet_id = var.subnet_id
  vpc_security_group_ids = [var.security_group_id]
  iam_instance_profile = var.instance_profile_name
  associate_public_ip_address = true
  metadata_options { http_tokens = "required" }
  root_block_device {
    volume_size = 8
    volume_type = "gp3"
    encrypted = true
    delete_on_termination = true
  }
  tags = {
    Name = "dev-test-server"
    Env = var.environment
    AutoShutdown = var.auto_shutdown
    ManagedBy = "Terraform"
    Project = var.project_name
  }
}
