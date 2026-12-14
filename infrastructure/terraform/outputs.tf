# Terraform Outputs for KEYSAI Infrastructure

# Networking Outputs
output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "Public subnet A ID"
  value       = aws_subnet.public.id
}

output "subnet_b_id" {
  description = "Public subnet B ID"
  value       = aws_subnet.public_b.id
}

output "internet_gateway_id" {
  description = "Internet Gateway ID"
  value       = aws_internet_gateway.main.id
}

output "vector_db_security_group_id" {
  description = "Security group ID for vector database EC2"
  value       = aws_security_group.vector_db.id
}

# AWS Account Information
output "account_id" {
  description = "AWS Account ID"
  value       = local.account_id
}

output "region" {
  description = "AWS Region"
  value       = local.region
}

# DynamoDB Tables
output "tenants_table_name" {
  description = "Tenants DynamoDB table name"
  value       = aws_dynamodb_table.tenants.name
}

output "tenants_table_arn" {
  description = "Tenants DynamoDB table ARN"
  value       = aws_dynamodb_table.tenants.arn
}

output "payments_table_name" {
  description = "Payments DynamoDB table name"
  value       = aws_dynamodb_table.payments.name
}

output "payments_table_arn" {
  description = "Payments DynamoDB table ARN"
  value       = aws_dynamodb_table.payments.arn
}

output "maintenance_table_name" {
  description = "Maintenance requests DynamoDB table name"
  value       = aws_dynamodb_table.maintenance.name
}

output "maintenance_table_arn" {
  description = "Maintenance requests DynamoDB table ARN"
  value       = aws_dynamodb_table.maintenance.arn
}

output "leases_table_name" {
  description = "Leases DynamoDB table name"
  value       = aws_dynamodb_table.leases.name
}

output "leases_table_arn" {
  description = "Leases DynamoDB table ARN"
  value       = aws_dynamodb_table.leases.arn
}

output "call_logs_table_name" {
  description = "Call logs DynamoDB table name"
  value       = aws_dynamodb_table.call_logs.name
}

output "call_logs_table_arn" {
  description = "Call logs DynamoDB table ARN"
  value       = aws_dynamodb_table.call_logs.arn
}

# CloudWatch
output "agent_runtime_log_group" {
  description = "CloudWatch log group for agent runtime"
  value       = aws_cloudwatch_log_group.agent_runtime.name
}

output "lambda_tools_log_group" {
  description = "CloudWatch log group for Lambda tools"
  value       = aws_cloudwatch_log_group.lambda_tools.name
}

# SNS
output "alerts_topic_arn" {
  description = "SNS topic ARN for alerts"
  value       = aws_sns_topic.alerts.arn
}

# Budget
output "budget_name" {
  description = "AWS Budget name"
  value       = aws_budgets_budget.cost_control.name
}

# Resource Prefix
output "resource_prefix" {
  description = "Resource naming prefix"
  value       = local.prefix
}

# EC2 Vector DB
output "vector_db_instance_id" {
  description = "Vector DB EC2 instance ID"
  value       = aws_instance.vector_db.id
}

output "vector_db_public_ip" {
  description = "Vector DB public IP address"
  value       = aws_eip.vector_db.public_ip
}

output "vector_db_private_ip" {
  description = "Vector DB private IP address"
  value       = aws_instance.vector_db.private_ip
}

# ECR Repositories
output "agent_runtime_ecr_repository_url" {
  description = "ECR repository URL for agent runtime"
  value       = aws_ecr_repository.agent_runtime.repository_url
}

output "embedding_model_ecr_repository_url" {
  description = "ECR repository URL for embedding model"
  value       = aws_ecr_repository.embedding_model.repository_url
}

# Lambda Functions
output "lambda_functions" {
  description = "Map of Lambda function names and ARNs"
  value = {
    verify_tenant              = aws_lambda_function.verify_tenant.arn
    process_rent_payment       = aws_lambda_function.process_rent_payment.arn
    get_payment_history        = aws_lambda_function.get_payment_history.arn
    submit_maintenance_request = aws_lambda_function.submit_maintenance_request.arn
    check_maintenance_status   = aws_lambda_function.check_maintenance_status.arn
    get_lease_details          = aws_lambda_function.get_lease_details.arn
    initiate_lease_renewal     = aws_lambda_function.initiate_lease_renewal.arn
    log_call_outcome           = aws_lambda_function.log_call_outcome.arn
    embedding_service          = aws_lambda_function.embedding_service.arn
    rag_retrieval              = aws_lambda_function.rag_retrieval.arn
  }
}

# Amazon Connect
output "connect_instance_id" {
  description = "Connect instance ID"
  value       = aws_connect_instance.keysai.id
}

output "connect_instance_arn" {
  description = "Connect instance ARN"
  value       = aws_connect_instance.keysai.arn
}

output "connect_general_queue_id" {
  description = "Connect general queue ID"
  value       = aws_connect_queue.general.queue_id
}

output "connect_emergency_queue_id" {
  description = "Connect emergency queue ID"
  value       = aws_connect_queue.emergency.queue_id
}

# Amazon Lex
output "lex_bot_id" {
  description = "Lex bot ID"
  value       = aws_lexv2models_bot.keysai.id
}

output "lex_bot_name" {
  description = "Lex bot name"
  value       = aws_lexv2models_bot.keysai.name
}

# Note: Bot alias needs to be created manually
# output "lex_bot_alias_id" {
#   description = "Lex bot alias ID"
#   value       = "Create manually via Console/CLI"
# }

# Bedrock Guardrails
output "guardrail_id" {
  description = "Bedrock guardrail ID"
  value       = aws_bedrock_guardrail.keysai.guardrail_id
}

output "guardrail_version" {
  description = "Bedrock guardrail version"
  value       = aws_bedrock_guardrail_version.keysai_v1.version
}

# ECS
output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.agent_runtime.name
}

output "ecs_service_name" {
  description = "ECS service name"
  value       = aws_ecs_service.agent_runtime_with_lb.name
}

output "agent_runtime_alb_dns" {
  description = "Agent runtime ALB DNS name"
  value       = aws_lb.agent_runtime.dns_name
}

output "agent_runtime_url" {
  description = "Agent runtime URL"
  value       = "http://${aws_lb.agent_runtime.dns_name}"
}

# Connect Cases
# Note: Cases resources need to be created manually via Console/CLI
# output "cases_domain_id" {
#   description = "Connect Cases domain ID"
#   value       = "Create manually"
# }

output "create_case_lambda_arn" {
  description = "Lambda function ARN for creating cases"
  value       = aws_lambda_function.create_case.arn
}

# IAM Roles
output "iam_roles" {
  description = "Map of IAM role ARNs"
  value = {
    lambda_execution   = aws_iam_role.lambda_execution.arn
    bedrock_agent      = aws_iam_role.bedrock_agent.arn
    ecs_task_execution = aws_iam_role.ecs_task_execution.arn
    ecs_task           = aws_iam_role.ecs_task.arn
    connect            = aws_iam_role.connect.arn
    lex                = aws_iam_role.lex.arn
    ec2_vector_db      = aws_iam_role.ec2_vector_db.arn
  }
}

# Summary Output
output "deployment_summary" {
  description = "Summary of deployed resources"
  value = {
    prefix              = local.prefix
    region              = local.region
    account_id          = local.account_id
    vpc_id              = aws_vpc.main.id
    subnet_id           = aws_subnet.public.id
    vector_db_ip        = aws_eip.vector_db.public_ip
    agent_runtime_url   = "http://${aws_lb.agent_runtime.dns_name}"
    connect_instance_id = aws_connect_instance.keysai.id
    lex_bot_id          = aws_lexv2models_bot.keysai.id
    guardrail_id        = aws_bedrock_guardrail.keysai.guardrail_id
    tenants_table       = aws_dynamodb_table.tenants.name
    payments_table      = aws_dynamodb_table.payments.name
    maintenance_table   = aws_dynamodb_table.maintenance.name
    leases_table        = aws_dynamodb_table.leases.name
    call_logs_table     = aws_dynamodb_table.call_logs.name
    agent_runtime_ecr   = aws_ecr_repository.agent_runtime.repository_url
    embedding_model_ecr = aws_ecr_repository.embedding_model.repository_url
  }
}
