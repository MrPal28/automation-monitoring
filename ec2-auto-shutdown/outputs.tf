output "instance_id" { value = module.ec2.instance_id }
output "public_ip" { value = module.ec2.public_ip }
output "private_ip" { value = module.ec2.private_ip }
output "vpc_id" { value = module.networking.vpc_id }
