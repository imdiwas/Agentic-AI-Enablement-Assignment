# Layer 1: Amazon Connect - instance, hours, general + emergency queues, contact flow, phone number.

# Prompts are spoken with Amazon Polly neural voices: Connect's default voice (Joanna)
# auto-resolves to the neural engine, and the Lex locale uses Joanna neural.
resource "aws_connect_instance" "keysai" {
  instance_alias                   = local.prefix_lower # Connect stores the alias in lower case
  identity_management_type         = "CONNECT_MANAGED"
  inbound_calls_enabled            = true
  outbound_calls_enabled           = true # lets the CCP softphone dial the tenant line for test calls
  contact_flow_logs_enabled        = true
  contact_lens_enabled             = false
  auto_resolve_best_voices_enabled = true
}

resource "aws_connect_hours_of_operation" "business" {
  instance_id = aws_connect_instance.keysai.id
  name        = "${local.prefix}-business-hours"
  description = "Mon-Fri 9:00-18:00, Sat 10:00-16:00, closed Sunday"
  time_zone   = var.business_timezone

  dynamic "config" {
    for_each = { MONDAY = [9, 18], TUESDAY = [9, 18], WEDNESDAY = [9, 18], THURSDAY = [9, 18], FRIDAY = [9, 18], SATURDAY = [10, 16] }
    content {
      day = config.key
      start_time {
        hours   = config.value[0]
        minutes = 0
      }
      end_time {
        hours   = config.value[1]
        minutes = 0
      }
    }
  }
}

resource "aws_connect_hours_of_operation" "always" {
  instance_id = aws_connect_instance.keysai.id
  name        = "${local.prefix}-24x7"
  description = "Emergency queue: always open"
  time_zone   = var.business_timezone

  dynamic "config" {
    for_each = toset(["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"])
    content {
      day = config.value
      start_time {
        hours   = 0
        minutes = 0
      }
      end_time {
        hours   = 23
        minutes = 59
      }
    }
  }
}

resource "aws_connect_queue" "general" {
  instance_id           = aws_connect_instance.keysai.id
  name                  = "${local.prefix}-general"
  description           = "Routine tenant requests escalated to a property manager"
  hours_of_operation_id = aws_connect_hours_of_operation.business.hours_of_operation_id

  # Default outbound queue of the property-managers routing profile; CCP calls need a caller ID.
  dynamic "outbound_caller_config" {
    for_each = var.claim_phone_number ? [1] : []
    content {
      outbound_caller_id_name      = "Keystone Living"
      outbound_caller_id_number_id = aws_connect_phone_number.main[0].id
    }
  }
}

resource "aws_connect_queue" "emergency" {
  instance_id           = aws_connect_instance.keysai.id
  name                  = "${local.prefix}-emergency"
  description           = "Gas leak, flooding, structural damage, break-in"
  hours_of_operation_id = aws_connect_hours_of_operation.always.hours_of_operation_id
}

resource "aws_connect_routing_profile" "property_managers" {
  instance_id               = aws_connect_instance.keysai.id
  name                      = "${local.prefix}-property-managers"
  description               = "Staff who take escalated calls (emergencies first)"
  default_outbound_queue_id = aws_connect_queue.general.queue_id

  media_concurrencies {
    channel     = "VOICE"
    concurrency = 1
  }

  queue_configs {
    channel  = "VOICE"
    delay    = 0
    priority = 1
    queue_id = aws_connect_queue.emergency.queue_id
  }

  queue_configs {
    channel  = "VOICE"
    delay    = 0
    priority = 2
    queue_id = aws_connect_queue.general.queue_id
  }
}

# Lex bot and Lambda functions must be associated with the instance before the flow uses them.
resource "awscc_connect_integration_association" "lex" {
  instance_id      = aws_connect_instance.keysai.arn
  integration_type = "LEX_BOT"
  integration_arn  = awscc_lex_bot_alias.live.arn
}

resource "aws_connect_lambda_function_association" "escalation" {
  instance_id  = aws_connect_instance.keysai.id
  function_arn = aws_lambda_function.connect_escalation.arn
}

resource "aws_lambda_permission" "connect_invoke_escalation" {
  statement_id  = "AllowConnect"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.connect_escalation.function_name
  principal     = "connect.amazonaws.com"
  source_arn    = aws_connect_instance.keysai.arn
}

resource "awscc_connect_integration_association" "cases" {
  count            = var.associate_cases_with_connect ? 1 : 0
  instance_id      = aws_connect_instance.keysai.arn
  integration_type = "CASES_DOMAIN"
  integration_arn  = awscc_cases_domain.keysai.domain_arn
  tags             = local.cc_tags
}

resource "aws_connect_contact_flow" "main" {
  instance_id = aws_connect_instance.keysai.id
  name        = "${local.prefix}-main-inbound"
  description = "Hours check -> KEYSAI (Lex + agent) -> Complete / Escalate / EscalateEmergency"
  type        = "CONTACT_FLOW"
  content = templatefile("${local.repo_root}/layer1-connect/contact_flow.json.tftpl", {
    business_hours_arn    = aws_connect_hours_of_operation.business.arn
    lex_alias_arn         = awscc_lex_bot_alias.live.arn
    general_queue_arn     = aws_connect_queue.general.arn
    emergency_queue_arn   = aws_connect_queue.emergency.arn
    escalation_lambda_arn = aws_lambda_function.connect_escalation.arn
  })

  depends_on = [
    awscc_connect_integration_association.lex,
    aws_connect_lambda_function_association.escalation,
    aws_lambda_permission.connect_invoke_escalation,
  ]
}

resource "aws_connect_phone_number" "main" {
  count        = var.claim_phone_number ? 1 : 0
  target_arn   = aws_connect_instance.keysai.arn
  country_code = var.phone_country_code
  type         = var.phone_number_type
  description  = "${local.prefix} tenant line"
}

resource "aws_connect_phone_number_contact_flow_association" "main" {
  count           = var.claim_phone_number ? 1 : 0
  instance_id     = aws_connect_instance.keysai.id
  phone_number_id = aws_connect_phone_number.main[0].id
  contact_flow_id = aws_connect_contact_flow.main.contact_flow_id
}
