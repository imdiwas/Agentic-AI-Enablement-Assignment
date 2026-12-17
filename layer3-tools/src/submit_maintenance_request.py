"""Tool: submit_maintenance_request - create a non-emergency work order."""

from botocore.exceptions import ClientError

from common import (
    ToolError,
    detect_emergency,
    iso,
    new_id,
    require_unit,
    stable_id,
    table,
    tool_handler,
    utc_now,
)

ISSUE_TYPES = {"plumbing", "electrical", "hvac", "appliance", "pest", "lock_or_door", "general"}
ISSUE_ALIASES = {
    "heating": "hvac", "air_conditioning": "hvac", "ac": "hvac", "a/c": "hvac", "heat": "hvac",
    "lock": "lock_or_door", "door": "lock_or_door", "pests": "pest", "bugs": "pest",
    "other": "general", "": "general",
}
URGENCY_ALIASES = {
    "urgent": "urgent", "high": "urgent", "emergency": "urgent",
    "routine": "routine", "normal": "routine", "medium": "routine", "standard": "routine",
    "low": "low", "not_urgent": "low", "minor": "low",
}
# From maintenance_slas_and_process.md
RESPONSE_SLA = {
    "urgent": "within 24 hours",
    "routine": "within 2 to 5 business days",
    "low": "within 7 to 10 business days",
}


@tool_handler("submit_maintenance_request")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    description = " ".join(str(event.get("description") or "").split())[:500]
    if len(description) < 3:
        raise ToolError("missing_description", "Describe the problem before submitting the request.")

    # Defence in depth: emergencies must be escalated, never ticketed.
    emergency = detect_emergency(description)
    if emergency:
        return {
            "ok": False,
            "error": "emergency_detected",
            "emergency_type": emergency,
            "message": "This is an emergency. Do not create a ticket. Call transfer_to_human with emergency=true now.",
        }

    issue_raw = str(event.get("issue_type") or "").strip().lower().replace(" ", "_")
    issue_type = issue_raw if issue_raw in ISSUE_TYPES else ISSUE_ALIASES.get(issue_raw, "general")
    urgency = URGENCY_ALIASES.get(str(event.get("urgency") or "routine").strip().lower().replace(" ", "_"), "routine")
    permission = event.get("permission_to_enter")
    if isinstance(permission, str):
        permission = permission.strip().lower() in {"true", "yes", "y", "1"}
    call_id = str(event.get("call_id") or "").strip()

    request_id = stable_id("MNT", f"{call_id}|{unit}|{issue_type}|{description.lower()}") if call_id else new_id("MNT")
    now = iso(utc_now())
    item = {
        "request_id": request_id,
        "unit_number": unit,
        "issue_type": issue_type,
        "description": description,
        "urgency": urgency,
        "permission_to_enter": bool(permission) if permission is not None else False,
        "status": "submitted",
        "expected_response": RESPONSE_SLA[urgency],
        "channel": "phone_agent",
        "created_at": now,
        "updated_at": now,
    }
    if call_id:
        item["call_id"] = call_id

    maintenance = table("MAINTENANCE_TABLE")
    duplicate = False
    try:
        maintenance.put_item(Item=item, ConditionExpression="attribute_not_exists(request_id)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        item = maintenance.get_item(Key={"request_id": request_id})["Item"]
        duplicate = True

    return {
        "ok": True,
        "request_id": item["request_id"],
        "status": item["status"],
        "issue_type": item["issue_type"],
        "urgency": item["urgency"],
        "expected_response": item["expected_response"],
        "permission_to_enter": item["permission_to_enter"],
        "created_at": item["created_at"],
        "duplicate_request": duplicate,
    }
