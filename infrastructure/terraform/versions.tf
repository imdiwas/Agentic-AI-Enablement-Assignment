terraform {
  # 1.10+ is needed for S3-native state locking (use_lockfile).
  required_version = ">= 1.10"

  # State bucket was created outside Terraform (versioned, SSE-S3, public access blocked).
  backend "s3" {
    bucket       = "diwas-keystoneliving-tfstate-834283091954"
    key          = "keysai/terraform.tfstate"
    region       = "eu-central-1"
    profile      = "prod"
    encrypt      = true
    use_lockfile = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
    # Cloud Control provider: Lex V2 version/alias, Connect Cases, Connect integrations.
    # The Lex bot itself is a CloudFormation stack (see lex.tf).
    awscc = {
      source  = "hashicorp/awscc"
      version = "~> 1.112"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.tags
  }
}

provider "awscc" {
  region = var.aws_region
}
