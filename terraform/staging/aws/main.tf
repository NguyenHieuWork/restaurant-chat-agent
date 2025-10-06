variable "vpc_id" {}

data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

data "aws_vpc" "camel_backend" {
  id = var.vpc_id
}
