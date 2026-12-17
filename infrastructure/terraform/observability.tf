# Layer 6: alarms, dashboard, saved Logs Insights queries, and the $30 budget.
# Metrics in namespace KEYSAI come from Embedded Metric Format logs written by
# the agent (Service=keysai-agent) and the Lex bridge (Service=keysai-bridge).

locals {
  runtime_log_group = "/aws/bedrock-agentcore/runtimes/${aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_id}-DEFAULT"
}

resource "aws_sns_topic" "alerts" {
  name = "${local.prefix}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_metric_alarm" "tool_failures" {
  alarm_name          = "${local.prefix}-tool-failures"
  alarm_description   = "A KEYSAI tool call failed (Lambda error or Gateway unreachable). Triggered on purpose by the tool-failure evaluation scenario."
  namespace           = "KEYSAI"
  metric_name         = "ToolErrors"
  dimensions          = { Service = "keysai-agent" }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "payment_lambda_errors" {
  alarm_name          = "${local.prefix}-payment-lambda-errors"
  alarm_description   = "process_rent_payment Lambda raised errors."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.tools["process_rent_payment"].function_name }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "emergency_escalation" {
  alarm_name          = "${local.prefix}-emergency-escalation"
  alarm_description   = "A caller reported a gas leak, flooding, structural damage or a break-in. Check the emergency queue and Connect Cases."
  namespace           = "KEYSAI"
  metric_name         = "EmergencyEscalations"
  dimensions          = { Service = "keysai-bridge" }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "agent_unavailable" {
  alarm_name          = "${local.prefix}-agent-unavailable"
  alarm_description   = "The Lex bridge could not reach the KEYSAI agent; callers are being transferred."
  namespace           = "KEYSAI"
  metric_name         = "AgentInvokeErrors"
  dimensions          = { Service = "keysai-bridge" }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "case_failures" {
  alarm_name          = "${local.prefix}-case-creation-failures"
  alarm_description   = "An escalation did not create a Connect Case."
  namespace           = "KEYSAI"
  metric_name         = "CaseFailures"
  dimensions          = { Service = "keysai-bridge" }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "slow_turns" {
  alarm_name          = "${local.prefix}-slow-turns"
  alarm_description   = "p90 agent turn latency above 10 seconds."
  namespace           = "KEYSAI"
  metric_name         = "TurnLatencyMs"
  dimensions          = { Service = "keysai-agent" }
  extended_statistic  = "p90"
  period              = 300
  evaluation_periods  = 1
  threshold           = 10000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "llm_cost_spike" {
  alarm_name          = "${local.prefix}-llm-cost-spike"
  alarm_description   = "More than $1 of model tokens in one hour."
  namespace           = "KEYSAI"
  metric_name         = "CostUSD"
  dimensions          = { Service = "keysai-agent" }
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_dashboard" "keysai" {
  dashboard_name = "${local.prefix}-KEYSAI"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title   = "Model tokens per 5 min", region = local.region, stat = "Sum", period = 300, view = "timeSeries"
          metrics = [["KEYSAI", "InputTokens", "Service", "keysai-agent"], [".", "OutputTokens", ".", "."]]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title   = "Model cost (USD) per hour", region = local.region, stat = "Sum", period = 3600, view = "timeSeries"
          metrics = [["KEYSAI", "CostUSD", "Service", "keysai-agent"]]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 12, height = 6
        properties = {
          title   = "Turn latency (ms)", region = local.region, period = 300, view = "timeSeries"
          metrics = [["KEYSAI", "TurnLatencyMs", "Service", "keysai-agent", { stat = "p50" }], ["...", { stat = "p90" }]]
        }
      },
      {
        type = "metric", x = 12, y = 6, width = 12, height = 6
        properties = {
          title = "Escalations, guardrail blocks, tool errors", region = local.region, stat = "Sum", period = 300, view = "timeSeries"
          metrics = [
            ["KEYSAI", "Escalations", "Service", "keysai-bridge"],
            [".", "EmergencyEscalations", ".", "."],
            [".", "GuardrailBlocks", ".", "keysai-agent"],
            [".", "ToolErrors", ".", "."],
          ]
        }
      },
      {
        type = "log", x = 0, y = 12, width = 24, height = 6
        properties = {
          title  = "Per-call token cost (last 24h)"
          region = local.region
          query  = "SOURCE '${local.runtime_log_group}' | fields call_id, InputTokens, OutputTokens, CostUSD | filter event = 'turn_complete' | stats sum(InputTokens) as input_tokens, sum(OutputTokens) as output_tokens, sum(CostUSD) as cost_usd, count(*) as turns by call_id | sort cost_usd desc | limit 50"
          view   = "table"
        }
      },
    ]
  })
}

resource "aws_cloudwatch_query_definition" "call_cost" {
  name            = "${local.prefix}/per-call-token-cost"
  log_group_names = [local.runtime_log_group]
  query_string    = <<-EOT
    fields call_id, InputTokens, OutputTokens, CostUSD
    | filter event = "turn_complete"
    | stats sum(InputTokens) as input_tokens, sum(OutputTokens) as output_tokens, sum(CostUSD) as cost_usd, sum(ModelCalls) as model_calls, count(*) as turns by call_id
    | sort cost_usd desc
  EOT
}

resource "aws_cloudwatch_query_definition" "call_trace" {
  name            = "${local.prefix}/call-trace"
  log_group_names = [local.runtime_log_group]
  query_string    = <<-EOT
    fields @timestamp, call_id, turn, action, TurnLatencyMs, InputTokens, OutputTokens, CostUSD, trace_id, steps.0.type, steps.0.name, steps.1.name, steps.2.name, steps.3.name
    | filter event = "turn_complete" and call_id = "REPLACE_WITH_CALL_ID"
    | sort @timestamp asc
  EOT
}

resource "aws_budgets_budget" "monthly" {
  name         = "${local.prefix}-budget"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = [50, 80, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.alert_email]
    }
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
