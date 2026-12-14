# Amazon Connect Cases for Escalation Management

# Note: Connect Cases resources are not fully supported in Terraform AWS provider v5.0
# These need to be created via AWS Console, CLI, or CloudFormation
# Configuration is documented here for reference

# Manual Setup Required:
# 1. Create Cases Domain in Console: <name-prefix>-KeystoneLiving-cases
# 2. Create Case Templates:
#    - General Escalation
#    - Emergency Escalation
# 3. Define Custom Fields:
#    - TenantName (Text)
#    - UnitNumber (Text)
#    - IntentName (Text)
#    - EscalationReason (Text)
#    - EmergencyType (SingleSelect: gas_leak, flooding, structural_damage, break_in)
#    - CallID (Text)
#    - EscalationTimestamp (DateTime)

# Reference configuration for CLI/CloudFormation:
locals {
  cases_config = {
    domain_name = "${local.prefix}-cases"

    templates = {
      general_escalation = {
        name        = "${local.prefix}-general-escalation"
        description = "Template for general escalation cases"
        fields      = ["TenantName", "UnitNumber", "IntentName", "EscalationReason", "CallID", "EscalationTimestamp"]
      }

      emergency_escalation = {
        name        = "${local.prefix}-emergency-escalation"
        description = "Template for emergency escalation cases"
        fields      = ["TenantName", "UnitNumber", "EmergencyType", "CallID", "EscalationTimestamp"]
        priority    = "High"
      }
    }

    fields = {
      tenant_name = {
        name        = "TenantName"
        type        = "Text"
        description = "Name of the tenant"
      }
      unit_number = {
        name        = "UnitNumber"
        type        = "Text"
        description = "Tenant's unit number"
      }
      intent_name = {
        name        = "IntentName"
        type        = "Text"
        description = "Lex intent that triggered escalation"
      }
      escalation_reason = {
        name        = "EscalationReason"
        type        = "Text"
        description = "Reason for escalating to human agent"
      }
      emergency_type = {
        name        = "EmergencyType"
        type        = "SingleSelect"
        description = "Type of emergency"
        options     = ["gas_leak", "flooding", "structural_damage", "break_in"]
      }
      call_id = {
        name        = "CallID"
        type        = "Text"
        description = "Connect contact ID"
      }
      escalation_timestamp = {
        name        = "EscalationTimestamp"
        type        = "DateTime"
        description = "When the escalation occurred"
      }
    }
  }
}

# Lambda Function to Create Cases
resource "aws_lambda_function" "create_case" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-create-case"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      CASES_DOMAIN_NAME = "${local.prefix}-cases"
      ENVIRONMENT       = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-create-case"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# IAM Policy for Lambda to Create Cases
resource "aws_iam_role_policy" "lambda_cases" {
  name = "${local.prefix}-lambda-cases-policy"
  role = aws_iam_role.lambda_execution.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "cases:CreateCase",
          "cases:UpdateCase",
          "cases:GetCase",
          "cases:SearchCases",
          "cases:GetDomain",
          "cases:ListDomains",
          "cases:GetTemplate",
          "cases:ListTemplates"
        ]
        Resource = "*"
      }
    ]
  })
}

# Lambda Permission for Connect to Invoke Case Creation
resource "aws_lambda_permission" "connect_create_case" {
  statement_id  = "AllowConnectInvokeCreateCase"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.create_case.function_name
  principal     = "connect.amazonaws.com"
  source_arn    = aws_connect_instance.keysai.arn
}

# Associate Case Creation Lambda with Connect
resource "aws_connect_lambda_function_association" "create_case" {
  function_arn = aws_lambda_function.create_case.arn
  instance_id  = aws_connect_instance.keysai.id
}

# CloudWatch Alarm - High Case Creation Rate
resource "aws_cloudwatch_metric_alarm" "high_case_creation" {
  alarm_name          = "${local.prefix}-high-case-creation-rate"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "1"
  metric_name         = "Invocations"
  namespace           = "AWS/Lambda"
  period              = "300"
  statistic           = "Sum"
  threshold           = "10"
  alarm_description   = "Alert when case creation rate is unusually high"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    FunctionName = aws_lambda_function.create_case.function_name
  }

  tags = local.common_tags
}
