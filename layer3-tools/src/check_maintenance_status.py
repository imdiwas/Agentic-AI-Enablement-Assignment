"""Tool: check_maintenance_status - one request by ID, or the latest requests for a unit."""

from boto3.dynamodb.conditions import Key

from common import normalize_unit, require_unit, table, tool_handler

MAINTENANCE_INDEX = "unit_number-created_at-index"
FIELDS = (
    "request_id", "issue_type", "description", "urgency", "status", "created_at",
    "expected_response", "assigned_to", "scheduled_for", "completed_at", "notes",
)


def _summary(item: dict) -> dict:
    return {k: item[k] for k in FIELDS if k in item}


@tool_handler("check_maintenance_status")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    maintenance = table("MAINTENANCE_TABLE")

    request_id = str(event.get("request_id") or "").strip().upper()
    if request_id:
        item = maintenance.get_item(Key={"request_id": request_id}).get("Item")
        if not item or normalize_unit(item.get("unit_number")) != unit:
            return {"ok": False, "error": "request_not_found", "message": f"No maintenance request {request_id} was found for this unit."}
        return {"ok": True, "unit_number": unit, "requests": [_summary(item)]}

    items = maintenance.query(
        IndexName=MAINTENANCE_INDEX,
        KeyConditionExpression=Key("unit_number").eq(unit),
        ScanIndexForward=False,
        Limit=3,
    ).get("Items", [])
    if not items:
        return {"ok": True, "unit_number": unit, "requests": [], "message": "There are no maintenance requests on file for this unit."}
    return {"ok": True, "unit_number": unit, "requests": [_summary(i) for i in items]}
