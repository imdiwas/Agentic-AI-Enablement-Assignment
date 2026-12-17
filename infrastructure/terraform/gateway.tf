# Layer 3: AgentCore Gateway (MCP). One Lambda target per tool, schemas from
# layer3-tools/tool_schemas.json. Inbound auth is AWS_IAM: only the agent runtime
# role may call it (SigV4). The gateway invokes the Lambdas with its own role.

data "aws_iam_policy_document" "agentcore_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["bedrock-agentcore.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:${local.partition}:bedrock-agentcore:${local.region}:${local.account_id}:*"]
    }
  }
}

resource "aws_iam_role" "gateway" {
  name               = "${local.prefix}-gateway-role"
  assume_role_policy = data.aws_iam_policy_document.agentcore_assume.json
}

resource "aws_iam_role_policy" "gateway_invoke_tools" {
  name = "invoke-tool-lambdas"
  role = aws_iam_role.gateway.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:InvokeFunction"]
      Resource = concat([for f in aws_lambda_function.tools : f.arn], [aws_lambda_function.embedding.arn])
    }]
  })
}

resource "aws_bedrockagentcore_gateway" "keysai" {
  name            = "${local.prefix}-gateway"
  description     = "KEYSAI tools over MCP"
  role_arn        = aws_iam_role.gateway.arn
  authorizer_type = "AWS_IAM"
  protocol_type   = "MCP"
}

resource "aws_bedrockagentcore_gateway_target" "tools" {
  for_each = local.tools

  gateway_identifier = aws_bedrockagentcore_gateway.keysai.gateway_id
  name               = replace(each.key, "_", "-")
  description        = substr(each.value.description, 0, 200)

  credential_provider_configuration {
    gateway_iam_role {}
  }

  target_configuration {
    mcp {
      lambda {
        lambda_arn = try(each.value.lambda, "") == "embedding_service" ? aws_lambda_function.embedding.arn : aws_lambda_function.tools[each.key].arn

        tool_schema {
          inline_payload {
            name        = each.key
            description = each.value.description

            input_schema {
              type = "object"

              dynamic "property" {
                for_each = each.value.properties
                content {
                  name        = property.key
                  type        = property.value.type
                  description = property.value.description
                  required    = contains(each.value.required, property.key)
                }
              }
            }
          }
        }
      }
    }
  }

  depends_on = [aws_iam_role_policy.gateway_invoke_tools]
}
