"""Tool: get_payment_history - recent payments, balance and next due date."""

from boto3.dynamodb.conditions import Key

from common import (
    business_today,
    first_of_next_month,
    normalize_unit,
    require_unit,
    table,
    tool_handler,
)

PAYMENTS_INDEX = "unit_number-created_at-index"


def _summary(item: dict) -> dict:
    return {
        "transaction_id": item["transaction_id"],
        "amount": item["amount"],
        "date": str(item["created_at"])[:10],
        "payment_method": item.get("method_description") or item.get("payment_method"),
        "status": item.get("status", "completed"),
    }


@tool_handler("get_payment_history")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    try:
        limit = int(event.get("limit") or 3)
    except (TypeError, ValueError):
        limit = 3
    limit = max(1, min(limit, 12))

    tenant = table("TENANTS_TABLE").get_item(Key={"unit_number": unit}).get("Item") or {}
    payments_table = table("PAYMENTS_TABLE")

    txn_id = str(event.get("transaction_id") or "").strip().upper()
    if txn_id:
        item = payments_table.get_item(Key={"transaction_id": txn_id}).get("Item")
        if not item or normalize_unit(item.get("unit_number")) != unit:
            return {"ok": False, "error": "payment_not_found", "message": f"No payment {txn_id} was found for this unit."}
        payments = [item]
    else:
        payments = payments_table.query(
            IndexName=PAYMENTS_INDEX,
            KeyConditionExpression=Key("unit_number").eq(unit),
            ScanIndexForward=False,
            Limit=limit,
        ).get("Items", [])

    return {
        "ok": True,
        "unit_number": unit,
        "monthly_rent": tenant.get("monthly_rent"),
        "balance_due": tenant.get("balance_due"),
        "next_due_date": first_of_next_month(business_today()).isoformat(),
        "payments": [_summary(p) for p in payments],
    }
