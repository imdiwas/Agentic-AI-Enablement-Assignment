"""Amazon Connect Cases: one case per escalation, with tenant name, intent and reason."""

from __future__ import annotations

import json
import logging
import os

import boto3

logger = logging.getLogger("keysai.cases")
_client = None


def _cases():
    global _client
    if _client is None:
        _client = boto3.client("connectcases")
    return _client


def _field_ids() -> dict:
    return json.loads(os.environ.get("CASE_FIELD_IDS", "{}"))


def create_escalation_case(*, emergency: bool, tenant_name: str | None, unit_number: str | None, intent: str,
                           reason: str, contact_id: str, channel: str, emergency_type: str | None = None,
                           summary: str | None = None) -> str:
    """Create the case and return its ID. The client token makes retries idempotent."""
    tenant_name = tenant_name or "Unverified caller"
    escalation_type = f"emergency:{emergency_type or 'unspecified'}" if emergency else "general"
    values = {
        "tenant_name": tenant_name,
        "unit_number": unit_number or "unknown",
        "intent": intent or "Unknown",
        "escalation_reason": reason or "Escalated by KEYSAI",
        "escalation_type": escalation_type,
        "contact_id": contact_id,
        "channel": channel,
        "call_summary": summary or "",
    }
    ids = _field_ids()
    title = f"{'EMERGENCY' if emergency else 'Escalation'}: {values['intent']} - {tenant_name}"
    fields = [{"id": "title", "value": {"stringValue": title[:500]}}]
    fields += [
        {"id": ids[name], "value": {"stringValue": str(value)[:1000]}}
        for name, value in values.items()
        if name in ids and value
    ]
    template = os.environ["CASE_TEMPLATE_EMERGENCY" if emergency else "CASE_TEMPLATE_GENERAL"]
    response = _cases().create_case(
        domainId=os.environ["CASES_DOMAIN_ID"],
        templateId=template,
        fields=fields,
        clientToken=f"{contact_id}-{'E' if emergency else 'G'}"[:64],
    )
    case_id = response["caseId"]

    instance_arn = os.environ.get("CONNECT_INSTANCE_ARN")
    if channel == "voice" and instance_arn and contact_id:
        try:  # links the case to the call in the Connect agent workspace
            _cases().create_related_item(
                domainId=os.environ["CASES_DOMAIN_ID"],
                caseId=case_id,
                type="Contact",
                content={"contact": {"contactArn": f"{instance_arn}/contact/{contact_id}"}},
            )
        except Exception as exc:
            logger.warning("could not link case %s to contact %s: %s", case_id, contact_id, exc)
    logger.info(json.dumps({"event": "case_created", "case_id": case_id, "emergency": emergency,
                            "intent": values["intent"], "contact_id": contact_id}))
    return case_id
