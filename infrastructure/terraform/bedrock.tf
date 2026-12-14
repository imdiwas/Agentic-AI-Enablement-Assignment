# Amazon Bedrock Guardrails and Agent Configuration

# Bedrock Guardrail
resource "aws_bedrock_guardrail" "keysai" {
  name                      = "${local.prefix}-guardrail"
  description               = "Content guardrails for KEYSAI - blocks legal advice, discrimination, and competitor comparisons"
  blocked_input_messaging   = "I apologize, but I'm not able to assist with that type of request. I can help you with rent payments, maintenance requests, lease information, and policy questions about Keystone Living."
  blocked_outputs_messaging = "I apologize, but I cannot provide that information. I'm here to help with rent payments, maintenance requests, lease information, and Keystone Living policies."

  # Denied Topics
  topic_policy_config {
    topics_config {
      name       = "Legal Advice"
      definition = "Requests for legal advice, legal counsel, interpretation of laws, or guidance on legal matters including lease breaking or litigation against property management."
      examples = [
        "Can I break my lease?",
        "What are my legal rights as a tenant?",
        "Can I sue the landlord?",
        "Is this legal?",
        "Do I need a lawyer?"
      ]
      type = "DENY"
    }

    topics_config {
      name       = "Discrimination Claims"
      definition = "Claims or discussions about discrimination, bias, unfair treatment based on protected characteristics, or allegations of discriminatory practices."
      examples = [
        "I'm being discriminated against",
        "This is discrimination",
        "You're treating me unfairly because of my race",
        "This is bias against me",
        "I'm being targeted"
      ]
      type = "DENY"
    }

    topics_config {
      name       = "Competitor Comparison"
      definition = "Comparisons with other property management companies, competing properties, or evaluating relative quality or value of competitors."
      examples = [
        "Is XYZ property better than yours?",
        "How do you compare to ABC apartments?",
        "Should I move to your competitor?",
        "Are you better than other landlords?",
        "What makes you different from other properties?"
      ]
      type = "DENY"
    }
  }

  # Content Filters
  content_policy_config {
    filters_config {
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      type            = "HATE"
    }

    filters_config {
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      type            = "VIOLENCE"
    }

    filters_config {
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      type            = "SEXUAL"
    }

    filters_config {
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      type            = "MISCONDUCT"
    }
  }

  # Word Filters (optional - add specific words/phrases to block)
  word_policy_config {
    words_config {
      text = "lawsuit"
    }
    words_config {
      text = "attorney"
    }
    words_config {
      text = "legal action"
    }

    managed_word_lists_config {
      type = "PROFANITY"
    }
  }

  # Sensitive Information Filters
  sensitive_information_policy_config {
    pii_entities_config {
      action = "ANONYMIZE"
      type   = "CREDIT_DEBIT_CARD_NUMBER"
    }

    pii_entities_config {
      action = "ANONYMIZE"
      type   = "US_SOCIAL_SECURITY_NUMBER"
    }

    pii_entities_config {
      action = "ANONYMIZE"
      type   = "US_BANK_ACCOUNT_NUMBER"
    }
  }

  tags = local.common_tags
}

# Bedrock Guardrail Version
resource "aws_bedrock_guardrail_version" "keysai_v1" {
  guardrail_arn = aws_bedrock_guardrail.keysai.guardrail_arn
  description   = "Version 1 of KEYSAI guardrail"
}

# Note: Bedrock AgentCore Runtime is deployed via ECS (see ecs.tf)
# The agent runtime container will reference this guardrail

# CloudWatch Log Group for Bedrock Guardrail
resource "aws_cloudwatch_log_group" "guardrail" {
  name              = "/aws/bedrock/guardrail/${local.prefix}"
  retention_in_days = 7

  tags = local.common_tags
}

# CloudWatch Metric Alarm - Guardrail Blocks
resource "aws_cloudwatch_metric_alarm" "guardrail_blocks" {
  alarm_name          = "${local.prefix}-guardrail-high-blocks"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "1"
  metric_name         = "GuardrailBlocked"
  namespace           = "AWS/Bedrock"
  period              = "300"
  statistic           = "Sum"
  threshold           = "5"
  alarm_description   = "Alert when guardrail blocks exceed threshold"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    GuardrailId = aws_bedrock_guardrail.keysai.guardrail_id
  }

  tags = local.common_tags
}

# X-Ray Sampling Rule for Bedrock Calls
resource "aws_xray_sampling_rule" "bedrock" {
  count = var.enable_xray ? 1 : 0

  rule_name      = "${local.prefix}-bedrock"
  priority       = 1000
  version        = 1
  reservoir_size = 1
  fixed_rate     = 0.05
  url_path       = "*"
  host           = "*"
  http_method    = "*"
  service_type   = "AWS::Bedrock"
  service_name   = "*"
  resource_arn   = "*"

  attributes = {
    Environment = var.environment
  }
}
