"""Lambda called by the Connect contact flow (InvokeLambdaFunction block).

Creates a Connect Case for escalations that happen outside Lex: an
after-hours emergency reported with the keypad, and the system-error path.
Returns a flat string map, as the flow's STRING_MAP validation requires.
"""

from __future__ import annotations

import logging

from cases import create_escalation_case
from metrics import emit

logger = logging.getLogger()
logger.setLevel("INFO")


def handler(event, context):
    details = event.get("Details") or {}
    params = details.get("Parameters") or {}
    contact = details.get("ContactData") or {}
    emergency = str(params.get("emergency", "false")).lower() == "true"
    contact_id = contact.get("ContactId") or "unknown-contact"
    try:
        case_id = create_escalation_case(
            emergency=emergency,
            tenant_name=params.get("tenant_name") or None,
            unit_number=params.get("unit_number") or None,
            intent=params.get("intent") or ("EmergencyEscalation" if emergency else "Unknown"),
            reason=params.get("reason") or "Escalated by the contact flow",
            contact_id=contact_id,
            channel="voice",
            emergency_type=params.get("emergency_type") or None,
        )
        emit({"Escalations": 1, "EmergencyEscalations": int(emergency), "CaseFailures": 0},
             session_id=contact_id, source="contact_flow")
        return {"status": "created", "case_id": case_id}
    except Exception as exc:
        logger.exception("case creation failed")
        emit({"Escalations": 1, "EmergencyEscalations": int(emergency), "CaseFailures": 1},
             session_id=contact_id, source="contact_flow")
        return {"status": "error", "error": type(exc).__name__}
