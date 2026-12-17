# Read by the scripts in scripts/ (terraform output -json).

output "region" { value = local.region }
output "account_id" { value = local.account_id }
output "name_prefix" { value = local.prefix }
output "business_timezone" { value = var.business_timezone }

output "tenants_table" { value = aws_dynamodb_table.tenants.name }
output "leases_table" { value = aws_dynamodb_table.leases.name }
output "payments_table" { value = aws_dynamodb_table.payments.name }
output "maintenance_table" { value = aws_dynamodb_table.maintenance.name }
output "call_logs_table" { value = aws_dynamodb_table.call_logs.name }
output "sessions_table" { value = aws_dynamodb_table.sessions.name }

output "tool_functions" { value = { for k, f in aws_lambda_function.tools : k => f.function_name } }
output "embedding_function_name" { value = aws_lambda_function.embedding.function_name }
output "lex_bridge_function_name" { value = aws_lambda_function.lex_bridge.function_name }
output "fault_injection_parameter" { value = aws_ssm_parameter.fault_injection.name }

output "agent_ecr_repository_url" { value = aws_ecr_repository.agent.repository_url }
output "embedding_ecr_repository_url" { value = aws_ecr_repository.embedding.repository_url }
output "agent_runtime_arn" { value = aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_arn }
output "agent_runtime_id" { value = aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_id }
output "agent_runtime_log_group" { value = local.runtime_log_group }
output "gateway_id" { value = aws_bedrockagentcore_gateway.keysai.gateway_id }
output "gateway_url" { value = aws_bedrockagentcore_gateway.keysai.gateway_url }
output "model_id" { value = var.model_id }
output "guardrail_id" { value = aws_bedrock_guardrail.keysai.guardrail_id }
output "guardrail_version" { value = aws_bedrock_guardrail_version.keysai.version }

output "lex_bot_id" { value = aws_cloudformation_stack.lex_bot.outputs["BotId"] }
output "lex_bot_alias_id" { value = awscc_lex_bot_alias.live.bot_alias_id }
output "lex_bot_alias_arn" { value = awscc_lex_bot_alias.live.arn }
output "lex_locale_id" { value = local.lex.locale_id }
output "lex_conversation_log_group" { value = aws_cloudwatch_log_group.lex_conversations.name }

output "connect_instance_id" { value = aws_connect_instance.keysai.id }
output "connect_instance_arn" { value = aws_connect_instance.keysai.arn }
output "connect_access_url" { value = "https://${lower(aws_connect_instance.keysai.instance_alias)}.my.connect.aws/" }
output "connect_contact_flow_id" { value = aws_connect_contact_flow.main.contact_flow_id }
output "connect_business_hours_id" { value = aws_connect_hours_of_operation.business.hours_of_operation_id }
output "phone_number" { value = var.claim_phone_number ? aws_connect_phone_number.main[0].phone_number : null }
output "general_queue_id" { value = aws_connect_queue.general.queue_id }
output "emergency_queue_id" { value = aws_connect_queue.emergency.queue_id }

output "cases_domain_id" { value = awscc_cases_domain.keysai.domain_id }
output "case_template_ids" {
  value = { general = awscc_cases_template.general.template_id, emergency = awscc_cases_template.emergency.template_id }
}
output "case_field_ids" { value = { for k, f in awscc_cases_field.keysai : k => f.field_id } }

output "vector_db_instance_id" { value = aws_instance.vector_db.id }
output "vector_db_private_ip" { value = aws_instance.vector_db.private_ip }
output "alerts_topic_arn" { value = aws_sns_topic.alerts.arn }
output "dashboard_name" { value = aws_cloudwatch_dashboard.keysai.dashboard_name }
output "alarm_names" {
  value = {
    tool_failures        = aws_cloudwatch_metric_alarm.tool_failures.alarm_name
    payment_lambda       = aws_cloudwatch_metric_alarm.payment_lambda_errors.alarm_name
    emergency_escalation = aws_cloudwatch_metric_alarm.emergency_escalation.alarm_name
    agent_unavailable    = aws_cloudwatch_metric_alarm.agent_unavailable.alarm_name
    case_failures        = aws_cloudwatch_metric_alarm.case_failures.alarm_name
  }
}
