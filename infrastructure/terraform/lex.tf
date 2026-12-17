# Layer 2: Lex V2 bot built from layer2-lex/intents.json. Voice output uses Amazon
# Polly neural TTS (a separate model from the Claude reasoning model).

locals {
  lex = jsondecode(file("${local.repo_root}/layer2-lex/intents.json"))

  # CloudFormation property names (the bot is created through a CloudFormation stack, see below).
  # When fulfillment updates are active, Lex requires StartResponse, UpdateResponse and
  # TimeoutInSeconds; without UpdateResponse the locale build fails.
  fulfillment_hook = {
    Enabled = true
    FulfillmentUpdatesSpecification = {
      Active           = true
      TimeoutInSeconds = 30
      StartResponse = {
        DelayInSeconds = 3
        AllowInterrupt = true
        MessageGroups  = [{ Message = { PlainTextMessage = { Value = "One moment." } } }]
      }
      UpdateResponse = {
        FrequencyInSeconds = 10
        AllowInterrupt     = true
        MessageGroups      = [{ Message = { PlainTextMessage = { Value = "Still working on that." } } }]
      }
    }
  }

  # Null properties are dropped: CloudFormation templates do not accept null values.
  lex_intents = [
    for intent in local.lex.intents : { for k, v in {
      Name                  = intent.name
      Description           = intent.description
      ParentIntentSignature = try(intent.parent_intent_signature, null)
      SampleUtterances      = length(intent.utterances) > 0 ? [for u in intent.utterances : { Utterance = u }] : null
      FulfillmentCodeHook   = local.fulfillment_hook
    } : k => v if v != null }
  ]

  cfn_tags = [for k, v in local.tags : { Key = k, Value = v }]
}

# ---------------------------------------------------------------- fulfillment Lambdas
data "archive_file" "fulfillment" {
  type        = "zip"
  source_dir  = "${local.repo_root}/layer2-lex/fulfillment"
  output_path = "${path.module}/.build/fulfillment.zip"
  excludes    = ["__pycache__", "**/__pycache__/**", "*.pyc"]
}

resource "aws_iam_role" "fulfillment" {
  name               = "${local.prefix}-lex-fulfillment-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "fulfillment" {
  statement {
    sid       = "InvokeAgent"
    actions   = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = [aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_arn, "${aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_arn}/*"]
  }
  statement {
    sid       = "ConnectCases"
    actions   = ["cases:CreateCase", "cases:CreateRelatedItem"]
    resources = ["${awscc_cases_domain.keysai.domain_arn}", "${awscc_cases_domain.keysai.domain_arn}/*"]
  }
  statement {
    sid       = "LogEmergencyOutcome"
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.tools["log_call_outcome"].arn]
  }
}

resource "aws_iam_role_policy" "fulfillment" {
  name   = "keysai-fulfillment"
  role   = aws_iam_role.fulfillment.id
  policy = data.aws_iam_policy_document.fulfillment.json
}

resource "aws_iam_role_policy_attachment" "fulfillment_logs" {
  role       = aws_iam_role.fulfillment.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "fulfillment_xray" {
  role       = aws_iam_role.fulfillment.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

locals {
  case_env = {
    CASES_DOMAIN_ID         = awscc_cases_domain.keysai.domain_id
    CASE_TEMPLATE_GENERAL   = awscc_cases_template.general.template_id
    CASE_TEMPLATE_EMERGENCY = awscc_cases_template.emergency.template_id
    CASE_FIELD_IDS          = jsonencode({ for k, f in awscc_cases_field.keysai : k => f.field_id })
    CONNECT_INSTANCE_ARN    = aws_connect_instance.keysai.arn
    METRIC_NAMESPACE        = "KEYSAI"
  }
}

resource "aws_cloudwatch_log_group" "lex_bridge" {
  name              = "/aws/lambda/${local.prefix}-lex-bridge"
  retention_in_days = local.log_retention_days
}

resource "aws_lambda_function" "lex_bridge" {
  function_name    = "${local.prefix}-lex-bridge"
  description      = "Lex V2 fulfillment: sends each caller turn to the KEYSAI agent on AgentCore Runtime"
  role             = aws_iam_role.fulfillment.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "lex_bridge.handler"
  filename         = data.archive_file.fulfillment.output_path
  source_code_hash = data.archive_file.fulfillment.output_base64sha256
  timeout          = 30
  memory_size      = 256

  environment {
    variables = merge(local.case_env, {
      AGENT_RUNTIME_ARN         = aws_bedrockagentcore_agent_runtime.keysai.agent_runtime_arn
      LOG_CALL_OUTCOME_FUNCTION = aws_lambda_function.tools["log_call_outcome"].function_name
    })
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.lex_bridge, aws_iam_role_policy_attachment.fulfillment_logs]
}

resource "aws_cloudwatch_log_group" "connect_escalation" {
  name              = "/aws/lambda/${local.prefix}-connect-escalation"
  retention_in_days = local.log_retention_days
}

resource "aws_lambda_function" "connect_escalation" {
  function_name    = "${local.prefix}-connect-escalation"
  description      = "Creates Connect Cases for escalations made by the contact flow (after hours, errors)"
  role             = aws_iam_role.fulfillment.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "connect_escalation.handler"
  filename         = data.archive_file.fulfillment.output_path
  source_code_hash = data.archive_file.fulfillment.output_base64sha256
  timeout          = 8
  memory_size      = 256

  environment {
    variables = local.case_env
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.connect_escalation, aws_iam_role_policy_attachment.fulfillment_logs]
}

# ---------------------------------------------------------------- bot
data "aws_iam_policy_document" "lex_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lexv2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lex" {
  name               = "${local.prefix}-lex-role"
  assume_role_policy = data.aws_iam_policy_document.lex_assume.json
}

resource "aws_cloudwatch_log_group" "lex_conversations" {
  name              = "/aws/lex/${local.prefix}-KEYSAI"
  retention_in_days = local.log_retention_days
}

resource "aws_iam_role_policy" "lex" {
  name = "polly-and-conversation-logs"
  role = aws_iam_role.lex.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["polly:SynthesizeSpeech"], Resource = "*" },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.lex_conversations.arn}:*"
      },
    ]
  })
}

# The bot is a CloudFormation stack rather than awscc_lex_bot. BotLocales is write-only in the
# AWS::Lex::Bot schema, and awscc (1.112) replaces the whole bot_locales set with the empty
# Cloud Control read after create/update, so every apply fails with "inconsistent result
# after apply". CloudFormation handles write-only properties itself.
resource "aws_cloudformation_stack" "lex_bot" {
  name       = "${local.prefix}-lex-bot"
  on_failure = "DELETE"

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "KEYSAI Lex V2 bot (managed by Terraform, infrastructure/terraform/lex.tf)"
    Resources = {
      Bot = {
        Type = "AWS::Lex::Bot"
        Properties = {
          Name                    = "${local.prefix}-KEYSAI"
          Description             = "KEYSAI - Keystone Living tenant voice assistant"
          RoleArn                 = aws_iam_role.lex.arn
          IdleSessionTTLInSeconds = 300
          AutoBuildBotLocales     = true
          DataPrivacy             = { ChildDirected = false }

          BotLocales = [{
            LocaleId               = local.lex.locale_id
            Description            = "English (US)"
            NluConfidenceThreshold = local.lex.nlu_confidence_threshold
            VoiceSettings          = { VoiceId = var.polly_voice_id, Engine = local.lex.voice.engine }
            Intents                = local.lex_intents
          }]

          TestBotAliasSettings = {
            BotAliasLocaleSettings = [{
              LocaleId = local.lex.locale_id
              BotAliasLocaleSetting = {
                Enabled = true
                CodeHookSpecification = {
                  LambdaCodeHook = { CodeHookInterfaceVersion = "1.0", LambdaArn = aws_lambda_function.lex_bridge.arn }
                }
              }
            }]
          }

          BotTags          = local.cfn_tags
          TestBotAliasTags = local.cfn_tags
        }
      }
    }
    Outputs = {
      BotId  = { Value = { Ref = "Bot" } }
      BotArn = { Value = { "Fn::GetAtt" = ["Bot", "Arn"] } }
    }
  })

  timeouts {
    create = "30m"
    update = "30m"
    delete = "30m"
  }

  depends_on = [aws_iam_role_policy.lex]
}

resource "awscc_lex_bot_version" "keysai" {
  bot_id      = aws_cloudformation_stack.lex_bot.outputs["BotId"]
  description = "KEYSAI release"
  bot_version_locale_specification = [{
    locale_id                  = local.lex.locale_id
    bot_version_locale_details = { source_bot_version = "DRAFT" }
  }]

  lifecycle {
    create_before_destroy = true
    replace_triggered_by  = [aws_cloudformation_stack.lex_bot]
  }
}

resource "awscc_lex_bot_alias" "live" {
  bot_id         = aws_cloudformation_stack.lex_bot.outputs["BotId"]
  bot_alias_name = "live"
  bot_version    = awscc_lex_bot_version.keysai.bot_version
  description    = "Alias used by the Connect contact flow"
  bot_alias_tags = local.cc_tags

  bot_alias_locale_settings = [{
    locale_id = local.lex.locale_id
    bot_alias_locale_setting = {
      enabled = true
      code_hook_specification = {
        lambda_code_hook = { code_hook_interface_version = "1.0", lambda_arn = aws_lambda_function.lex_bridge.arn }
      }
    }
  }]

  conversation_log_settings = {
    text_log_settings = [{
      enabled = true
      destination = {
        cloudwatch = { cloudwatch_log_group_arn = aws_cloudwatch_log_group.lex_conversations.arn, log_prefix = "live/" }
      }
    }]
  }
}

resource "aws_lambda_permission" "lex_invoke_bridge" {
  statement_id  = "AllowLexV2"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.lex_bridge.function_name
  principal     = "lexv2.amazonaws.com"
  source_arn    = "arn:${local.partition}:lex:${local.region}:${local.account_id}:bot-alias/${aws_cloudformation_stack.lex_bot.outputs["BotId"]}/*"
}
