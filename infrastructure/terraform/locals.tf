data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
data "aws_partition" "current" {}

locals {
  repo_root = "${path.module}/../.."

  # Naming: <your-name>-KeystoneLiving prefix on every resource.
  prefix       = "${var.name_prefix}-KeystoneLiving"
  prefix_lower = lower(local.prefix)             # ECR repositories must be lower case
  prefix_snake = replace(local.prefix, "-", "_") # AgentCore Runtime names allow no hyphens

  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
  partition  = data.aws_partition.current.partition

  # Key casing (Creator, Project, Name) is enforced by the AWS Organizations tag policy.
  tags = {
    Creator     = "Diwas"
    Project     = "Diwas Keystone Living"
    Company     = "KeystoneLiving"
    Owner       = var.name_prefix
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
  # The awscc provider has no default_tags, so its resources take this list explicitly.
  cc_tags = [for k, v in local.tags : { key = k, value = v }]

  # Tool contracts shared by the Lambda functions, the Gateway targets and the agent.
  tools        = jsondecode(file("${local.repo_root}/layer3-tools/tool_schemas.json")).tools
  lambda_tools = { for name, tool in local.tools : name => tool if try(tool.lambda, "") == "" }

  table_env = {
    TENANTS_TABLE     = aws_dynamodb_table.tenants.name
    LEASES_TABLE      = aws_dynamodb_table.leases.name
    PAYMENTS_TABLE    = aws_dynamodb_table.payments.name
    MAINTENANCE_TABLE = aws_dynamodb_table.maintenance.name
    CALL_LOGS_TABLE   = aws_dynamodb_table.call_logs.name
  }

  log_retention_days = 7
}
