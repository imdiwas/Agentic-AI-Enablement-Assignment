# Amazon Lex V2 Bot for KEYSAI NLU

# Note: Lex V2 resources in Terraform are complex and verbose.
# This provides the core structure. Full intent/slot definitions would be very large.
# Consider using AWS Console or CLI for initial bot creation, then import to Terraform.

# Lex Bot
resource "aws_lexv2models_bot" "keysai" {
  name                        = "${local.prefix}-bot"
  description                 = "KEYSAI - Keystone Living AI Voice Agent"
  idle_session_ttl_in_seconds = 300
  role_arn                    = aws_iam_role.lex.arn

  data_privacy {
    child_directed = false
  }

  tags = local.common_tags
}

# Lex Bot Locale (US English)
resource "aws_lexv2models_bot_locale" "en_us" {
  bot_id      = aws_lexv2models_bot.keysai.id
  bot_version = "DRAFT"
  locale_id   = "en_US"

  n_lu_intent_confidence_threshold = 0.40

  voice_settings {
    voice_id = "Joanna" # Amazon Polly Neural TTS voice
    engine   = "neural"
  }

  description = "English (US) locale for KEYSAI"
}

# Bot Version (DRAFT initially)
resource "aws_lexv2models_bot_version" "keysai_v1" {
  bot_id = aws_lexv2models_bot.keysai.id

  locale_specification = {
    en_US = {
      source_bot_version = "DRAFT"
    }
  }

  description = "Version 1 of KEYSAI bot"

  depends_on = [aws_lexv2models_bot_locale.en_us]
}

# Note: Bot Alias creation via Terraform has issues in AWS provider v5.0
# Create the alias manually via Console or CLI after bot version is created:
#
# aws lexv2-models create-bot-alias \
#   --bot-id <bot-id> \
#   --bot-alias-name production \
#   --bot-version <version-number>

locals {
  lex_alias_config = {
    bot_alias_name = "production"
    description    = "Production alias for KEYSAI"
    bot_version    = "1"

    locale_settings = {
      en_US = {
        enabled              = true
        code_hook_lambda_arn = aws_lambda_function.lex_fulfillment.arn
        code_hook_version    = "1.0"
      }
    }
  }
}

# Lambda Function for Lex Fulfillment
resource "aws_lambda_function" "lex_fulfillment" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-lex-fulfillment"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 512
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      AGENT_RUNTIME_ENDPOINT = "placeholder" # Will be updated after ECS deployment
      ENVIRONMENT            = var.environment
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
    Name = "${local.prefix}-lex-fulfillment"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# Lambda Permission for Lex to Invoke
resource "aws_lambda_permission" "lex_invocation" {
  statement_id  = "AllowExecutionFromLex"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.lex_fulfillment.function_name
  principal     = "lexv2.amazonaws.com"
  source_arn    = "${aws_lexv2models_bot.keysai.arn}/*"
}

# Note: Individual intents (PayRent, GetPaymentHistory, etc.) should be created
# via AWS Console or CLI due to complexity, then imported into Terraform state.
# Each intent requires:
# - Sample utterances
# - Slot types and slots
# - Fulfillment configuration
# - Confirmation prompts
# 
# Example intent structure (not deployable as-is, for reference):
# resource "aws_lexv2models_intent" "pay_rent" {
#   bot_id      = aws_lexv2models_bot.keysai.id
#   bot_version = "DRAFT"
#   locale_id   = "en_US"
#   intent_name = "PayRent"
#   
#   sample_utterances {
#     utterance = "I want to pay my rent"
#   }
#   sample_utterances {
#     utterance = "Pay rent"
#   }
#   sample_utterances {
#     utterance = "I need to make a payment"
#   }
#   
#   fulfillment_code_hook {
#     enabled = true
#   }
# }

# CloudWatch Log Group for Lex
resource "aws_cloudwatch_log_group" "lex" {
  name              = "/aws/lex/${local.prefix}"
  retention_in_days = 7

  tags = local.common_tags
}
