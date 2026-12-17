# Layer 3: the KEYSAI agent container on AgentCore Runtime. The agent loop, system
# prompt and tool calling live in layer3-agent-runtime/keysai. Image built and pushed
# by scripts/build_images.py (ARM64, as AgentCore Runtime requires).

resource "aws_ecr_repository" "agent" {
  name                 = "${local.prefix_lower}-agent"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "agent" {
  repository = aws_ecr_repository.agent.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 5 newest images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_iam_role" "agent_runtime" {
  name               = "${local.prefix}-agent-runtime-role"
  assume_role_policy = data.aws_iam_policy_document.agentcore_assume.json
}

data "aws_iam_policy_document" "agent_runtime" {
  statement {
    sid       = "PullImage"
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = [aws_ecr_repository.agent.arn]
  }
  statement {
    sid       = "EcrToken"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid       = "RuntimeLogs"
    actions   = ["logs:CreateLogGroup", "logs:DescribeLogStreams", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["arn:${local.partition}:logs:${local.region}:${local.account_id}:log-group:/aws/bedrock-agentcore/runtimes/*"]
  }
  statement {
    sid       = "DescribeLogGroups"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["arn:${local.partition}:logs:${local.region}:${local.account_id}:log-group:*"]
  }
  statement {
    sid       = "Tracing"
    actions   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules", "xray:GetSamplingTargets"]
    resources = ["*"]
  }
  statement {
    sid       = "RuntimeMetrics"
    actions   = ["cloudwatch:PutMetricData"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "cloudwatch:namespace"
      values   = ["bedrock-agentcore"]
    }
  }
  statement {
    sid     = "WorkloadIdentity"
    actions = ["bedrock-agentcore:GetWorkloadAccessToken", "bedrock-agentcore:GetWorkloadAccessTokenForJWT"]
    resources = [
      "arn:${local.partition}:bedrock-agentcore:${local.region}:${local.account_id}:workload-identity-directory/default",
      "arn:${local.partition}:bedrock-agentcore:${local.region}:${local.account_id}:workload-identity-directory/default/workload-identity/${local.prefix_snake}*",
    ]
  }
  statement {
    sid     = "ReasoningModel"
    actions = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
    resources = [
      "arn:${local.partition}:bedrock:*::foundation-model/*",
      "arn:${local.partition}:bedrock:*:${local.account_id}:inference-profile/*",
    ]
  }
  statement {
    sid       = "Guardrail"
    actions   = ["bedrock:ApplyGuardrail"]
    resources = [aws_bedrock_guardrail.keysai.guardrail_arn]
  }
  statement {
    sid       = "ToolsGateway"
    actions   = ["bedrock-agentcore:InvokeGateway"]
    resources = [aws_bedrockagentcore_gateway.keysai.gateway_arn]
  }
  statement {
    sid       = "SessionState"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem"]
    resources = [aws_dynamodb_table.sessions.arn]
  }
  statement {
    sid       = "CallCostLedger"
    actions   = ["dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.call_logs.arn]
  }
}

resource "aws_iam_role_policy" "agent_runtime" {
  name   = "keysai-agent"
  role   = aws_iam_role.agent_runtime.id
  policy = data.aws_iam_policy_document.agent_runtime.json
}

resource "aws_bedrockagentcore_agent_runtime" "keysai" {
  agent_runtime_name = "${local.prefix_snake}_KEYSAI"
  description        = "KEYSAI voice agent for Keystone Living"
  role_arn           = aws_iam_role.agent_runtime.arn

  agent_runtime_artifact {
    container_configuration {
      container_uri = "${aws_ecr_repository.agent.repository_url}:${var.agent_image_tag}"
    }
  }

  network_configuration {
    network_mode = "PUBLIC"
  }

  protocol_configuration {
    server_protocol = "HTTP"
  }

  # Short idle timeout keeps runtime memory charges low between calls.
  lifecycle_configuration = [{
    idle_runtime_session_timeout = 300
    max_lifetime                 = 3600
  }]

  environment_variables = {
    KEYSAI_REGION         = local.region
    MODEL_ID              = var.model_id
    PRICE_INPUT_PER_MTOK  = tostring(var.model_price_input_per_mtok)
    PRICE_OUTPUT_PER_MTOK = tostring(var.model_price_output_per_mtok)
    GUARDRAIL_ID          = aws_bedrock_guardrail.keysai.guardrail_id
    GUARDRAIL_VERSION     = aws_bedrock_guardrail_version.keysai.version
    GATEWAY_URL           = aws_bedrockagentcore_gateway.keysai.gateway_url
    SESSIONS_TABLE        = aws_dynamodb_table.sessions.name
    CALL_LOGS_TABLE       = aws_dynamodb_table.call_logs.name
    BUSINESS_TIMEZONE     = var.business_timezone
    METRIC_NAMESPACE      = "KEYSAI"
    LOG_LEVEL             = "INFO"
  }

  depends_on = [aws_iam_role_policy.agent_runtime, aws_bedrockagentcore_gateway_target.tools]
}
