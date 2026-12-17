# Layer 5: Amazon Connect Cases. Every escalation creates a case with the tenant
# name, intent and escalation reason (required fields on both templates).

locals {
  case_fields = {
    tenant_name       = "Tenant name"
    unit_number       = "Unit number"
    intent            = "Intent"
    escalation_reason = "Escalation reason"
    escalation_type   = "Escalation type"
    contact_id        = "Contact ID"
    channel           = "Channel"
    call_summary      = "Call summary"
  }
  required_case_fields = ["tenant_name", "intent", "escalation_reason"]
}

resource "awscc_cases_domain" "keysai" {
  name = "${local.prefix}-cases"
  tags = local.cc_tags
}

resource "awscc_cases_field" "keysai" {
  for_each = local.case_fields

  domain_id   = awscc_cases_domain.keysai.domain_id
  name        = "${local.prefix} ${each.value}"
  type        = "Text"
  description = "KEYSAI escalation: ${lower(each.value)}"
  tags        = local.cc_tags
}

resource "awscc_cases_layout" "escalation" {
  domain_id = awscc_cases_domain.keysai.domain_id
  name      = "${local.prefix}-escalation-layout"
  tags      = local.cc_tags

  content = {
    basic = {
      top_panel = {
        sections = [{
          field_group = {
            name   = "Escalation"
            fields = [for k in ["tenant_name", "unit_number", "intent", "escalation_type", "escalation_reason"] : { id = awscc_cases_field.keysai[k].field_id }]
          }
        }]
      }
      more_info = {
        sections = [{
          field_group = {
            name   = "Call"
            fields = [for k in ["contact_id", "channel", "call_summary"] : { id = awscc_cases_field.keysai[k].field_id }]
          }
        }]
      }
    }
  }
}

resource "awscc_cases_template" "general" {
  domain_id            = awscc_cases_domain.keysai.domain_id
  name                 = "${local.prefix}-general-escalation"
  description          = "Caller transferred to a property manager"
  status               = "Active"
  layout_configuration = { default_layout = awscc_cases_layout.escalation.layout_id }
  required_fields      = [for k in local.required_case_fields : { field_id = awscc_cases_field.keysai[k].field_id }]
  tags                 = local.cc_tags
}

resource "awscc_cases_template" "emergency" {
  domain_id            = awscc_cases_domain.keysai.domain_id
  name                 = "${local.prefix}-emergency-escalation"
  description          = "Gas leak, flooding, structural damage or break-in"
  status               = "Active"
  layout_configuration = { default_layout = awscc_cases_layout.escalation.layout_id }
  required_fields      = [for k in local.required_case_fields : { field_id = awscc_cases_field.keysai[k].field_id }]
  tags                 = local.cc_tags
}
