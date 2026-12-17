# Layer 5: Bedrock Guardrails. Denied topics come from layer5-guardrails/denied_topics.json.
# The agent passes this guardrail on every Converse call (guardrailConfig).

locals {
  guardrail_config = jsondecode(file("${local.repo_root}/layer5-guardrails/denied_topics.json"))
}

resource "aws_bedrock_guardrail" "keysai" {
  name                      = "${local.prefix}-guardrail"
  description               = "KEYSAI denied topics: legal advice, discrimination claims, competitor comparison"
  blocked_input_messaging   = local.guardrail_config.blocked_input_message
  blocked_outputs_messaging = local.guardrail_config.blocked_output_message

  topic_policy_config {
    dynamic "topics_config" {
      for_each = local.guardrail_config.topics
      content {
        name       = topics_config.value.name
        definition = topics_config.value.definition
        examples   = topics_config.value.examples
        type       = "DENY"
      }
    }
  }

  content_policy_config {
    filters_config {
      type            = "HATE"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
    }
    filters_config {
      type            = "SEXUAL"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
    }
    # LOW so callers describing a break-in or a frustrating situation are not blocked.
    filters_config {
      type            = "VIOLENCE"
      input_strength  = "LOW"
      output_strength = "LOW"
    }
    filters_config {
      type            = "MISCONDUCT"
      input_strength  = "LOW"
      output_strength = "LOW"
    }
    filters_config {
      type            = "PROMPT_ATTACK"
      input_strength  = "MEDIUM"
      output_strength = "NONE"
    }
  }
}

resource "aws_bedrock_guardrail_version" "keysai" {
  guardrail_arn = aws_bedrock_guardrail.keysai.guardrail_arn
  description   = "Published for the KEYSAI agent"

  lifecycle {
    replace_triggered_by = [aws_bedrock_guardrail.keysai]
  }
}
