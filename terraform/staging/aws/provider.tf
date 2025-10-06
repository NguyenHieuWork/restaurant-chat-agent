provider "aws" {
  region = "ap-northeast-1"
  profile = "stg"

  default_tags {
    tags = {
      Env       = "stg"
      ManagedBy = "terraform"
      Repos     = "https://github.com/tacoms-inc-dev/camel-ai-call-backend-python"
      Project   = "camelaicall"
    }
  }
}

terraform {
  required_version = "~> 1.12"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.4.0"
    }
  }

  backend "s3" {
    bucket       = "stg-camelaicall-tfstate"
    region       = "ap-northeast-1"
    key          = "aws.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}
