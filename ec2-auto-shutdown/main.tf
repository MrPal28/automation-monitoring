module "networking" {
  source       = "./modules/networking"
  project_name = var.project_name
}
module "iam" {
  source       = "./modules/iam"
  project_name = var.project_name
}
module "ec2" {
  source                = "./modules/ec2"
  ec2_ami               = var.ami
  project_name          = var.project_name
  instance_type         = var.instance_type
  environment           = var.environment
  auto_shutdown         = var.auto_shutdown
  subnet_id             = module.networking.subnet_ids[0]
  security_group_id     = module.networking.security_group_id
  instance_profile_name = module.iam.instance_profile_name
}
