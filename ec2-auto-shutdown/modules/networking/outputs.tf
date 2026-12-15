output "vpc_id" { value = data.aws_vpc.default.id }
output "subnet_ids" { value = sort(data.aws_subnets.default.ids) }
output "security_group_id" { value = aws_security_group.ec2_sg.id }
