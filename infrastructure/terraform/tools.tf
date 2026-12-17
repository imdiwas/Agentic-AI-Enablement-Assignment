# Layer 3 tools: one Lambda function per tool, all built from layer3-tools/src.
# AgentCore Gateway exposes them to the agent over MCP (gateway.tf).

data "archive_file" "tools" {
  type        = "zip"
  source_dir  = "${local.repo_root}/layer3-tools/src"
  output_path = "${path.module}/.build/tools.zip"
  excludes    = ["__pycache__", "**/__pycache__/**", "*.pyc"]
}

# Switch used by the evaluation harness to simulate a tool outage, e.g. {"process_rent_payment":"error"}.
resource "aws_ssm_parameter" "fault_injection" {
  name        = "/${local.prefix}/fault-injection"
  description = "KEYSAI evaluation fault injection switch (JSON). {} = off."
  type        = "String"
  value       = "{}"

  lifecycle {
    ignore_changes = [value]
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "tools" {
  name               = "${local.prefix}-tools-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "tools" {
  statement {
    sid = "StateTables"
    actions = [
      "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query",
      "dynamodb:ConditionCheckItem",
    ]
    resources = flatten([
      for t in [aws_dynamodb_table.tenants, aws_dynamodb_table.leases, aws_dynamodb_table.payments,
      aws_dynamodb_table.maintenance, aws_dynamodb_table.call_logs] : [t.arn, "${t.arn}/index/*"]
    ])
  }

  statement {
    sid       = "FaultSwitch"
    actions   = ["ssm:GetParameter"]
    resources = [aws_ssm_parameter.fault_injection.arn]
  }
}

resource "aws_iam_role_policy" "tools" {
  name   = "state-access"
  role   = aws_iam_role.tools.id
  policy = data.aws_iam_policy_document.tools.json
}

resource "aws_iam_role_policy_attachment" "tools_logs" {
  role       = aws_iam_role.tools.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "tools_xray" {
  role       = aws_iam_role.tools.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

resource "aws_cloudwatch_log_group" "tools" {
  for_each          = local.lambda_tools
  name              = "/aws/lambda/${local.prefix}-${replace(each.key, "_", "-")}"
  retention_in_days = local.log_retention_days
}

resource "aws_lambda_function" "tools" {
  for_each = local.lambda_tools

  function_name    = "${local.prefix}-${replace(each.key, "_", "-")}"
  description      = "KEYSAI tool: ${each.key}"
  role             = aws_iam_role.tools.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = each.value.handler
  filename         = data.archive_file.tools.output_path
  source_code_hash = data.archive_file.tools.output_base64sha256
  timeout          = 15
  memory_size      = 256

  environment {
    variables = merge(local.table_env, {
      FAULT_PARAM       = aws_ssm_parameter.fault_injection.name
      BUSINESS_TIMEZONE = var.business_timezone
      LOG_LEVEL         = "INFO"
    })
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.tools, aws_iam_role_policy_attachment.tools_logs]
}
