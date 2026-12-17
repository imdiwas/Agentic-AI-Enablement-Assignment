"""Tool: log_call_outcome - write the outcome of a call to the CallLogs table.

The agent also adds token usage and cost to the same item (keyed by call_id),
so one record holds the outcome and the per-call cost.
"""

from datetime import timedelta

from common import ToolError, iso, normalize_unit, table, tool_handler, utc_now

OUTCOMES = {"resolved", "escalated", "emergency", "unverified", "failed", "abandoned", "in_progress"}
RETENTION_DAYS = 90


@tool_handler("log_call_outcome")
def handler(event: dict) -> dict:
    call_id = str(event.get("call_id") or "").strip()
    if not call_id:
        raise ToolError("missing_call_id", "call_id is required.")
    outcome = str(event.get("outcome") or "").strip().lower()
    if outcome not in OUTCOMES:
        outcome = "resolved" if outcome in {"success", "complete", "completed"} else "failed" if outcome else "in_progress"

    now = utc_now()
    values = {
        ":intent": str(event.get("intent") or "General")[:64],
        ":outcome": outcome,
        ":summary": " ".join(str(event.get("summary") or "").split())[:500],
        ":now": iso(now),
        ":exp": int((now + timedelta(days=RETENTION_DAYS)).timestamp()),
    }
    expression = (
        "SET intent = :intent, outcome = :outcome, summary = :summary, updated_at = :now, "
        "ended_at = :now, expires_at = :exp, created_at = if_not_exists(created_at, :now)"
    )
    unit = normalize_unit(event.get("unit_number"))
    if unit:
        expression += ", unit_number = :unit"
        values[":unit"] = unit
    if event.get("tenant_name"):
        expression += ", tenant_name = :tname"
        values[":tname"] = str(event["tenant_name"])[:100]
    if event.get("source"):
        expression += ", outcome_source = :src"
        values[":src"] = str(event["source"])[:32]

    table("CALL_LOGS_TABLE").update_item(
        Key={"call_id": call_id},
        UpdateExpression=expression,
        ExpressionAttributeValues=values,
    )
    return {"ok": True, "call_id": call_id, "outcome": outcome}
