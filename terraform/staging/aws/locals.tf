variable "env" {
  type    = string
  default = "stg"
}

variable "project" {
  type    = string
  default = "camelaicall"
}

locals {
  name_prefix = "${var.env}-${var.project}"
  account_id  = data.aws_caller_identity.current.account_id
}
