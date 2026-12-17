"""Tool: process_rent_payment - charge a payment method on file and record it.

The payment record and the tenant balance are written in one DynamoDB
transaction. When the agent passes call_id, the transaction ID is derived from
(call_id, unit, amount, method), so a retried call cannot charge twice.
"""

from botocore.exceptions import ClientError

from common import (
    ToolError,
    dynamodb,
    iso,
    money,
    new_id,
    require_unit,
    stable_id,
    table,
    tool_handler,
    to_jsonable,
    utc_now,
)

METHOD_ALIASES = {
    "card_on_file": "card_on_file",
    "card": "card_on_file",
    "credit_card": "card_on_file",
    "debit_card": "card_on_file",
    "credit": "card_on_file",
    "debit": "card_on_file",
    "bank_account_on_file": "bank_account_on_file",
    "bank": "bank_account_on_file",
    "bank_account": "bank_account_on_file",
    "ach": "bank_account_on_file",
    "checking": "bank_account_on_file",
    "checking_account": "bank_account_on_file",
}


def _method(raw) -> str:
    key = str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key not in METHOD_ALIASES:
        raise ToolError("invalid_payment_method", "Payment method must be card_on_file or bank_account_on_file.")
    return METHOD_ALIASES[key]


@tool_handler("process_rent_payment")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    amount = money(event.get("amount"))
    method = _method(event.get("payment_method"))
    call_id = str(event.get("call_id") or "").strip()

    tenants = table("TENANTS_TABLE")
    tenant = tenants.get_item(Key={"unit_number": unit}).get("Item")
    if not tenant or tenant.get("status", "active") != "active":
        raise ToolError("tenant_not_found", "No active tenant was found for this unit.")

    methods = tenant.get("payment_methods") or {}
    if method not in methods:
        raise ToolError("method_not_on_file", f"This tenant has no {method.replace('_', ' ')}.")

    monthly_rent = money(tenant.get("monthly_rent", 0))
    balance_due = money(tenant.get("balance_due", 0))
    limit = max(balance_due, monthly_rent) + monthly_rent
    if amount <= 0:
        raise ToolError("invalid_amount", "The payment amount must be greater than zero.")
    if amount > limit:
        raise ToolError(
            "amount_too_large",
            f"Phone payments are limited to ${limit:,.2f} for this account. Ask the caller to confirm the amount.",
        )

    now = iso(utc_now())
    txn_id = stable_id("TXN", f"{call_id}|{unit}|{amount}|{method}") if call_id else new_id("TXN")
    payments_table = table("PAYMENTS_TABLE")
    record = {
        "transaction_id": txn_id,
        "unit_number": unit,
        "tenant_id": tenant["tenant_id"],
        "amount": amount,
        "payment_method": method,
        "method_description": methods[method],
        "status": "completed",
        "channel": "phone_agent",
        "created_at": now,
    }
    if call_id:
        record["call_id"] = call_id

    client = dynamodb().meta.client  # resource client accepts native Python types
    try:
        client.transact_write_items(
            TransactItems=[
                {
                    "Put": {
                        "TableName": payments_table.name,
                        "Item": record,
                        "ConditionExpression": "attribute_not_exists(transaction_id)",
                    }
                },
                {
                    "Update": {
                        "TableName": tenants.name,
                        "Key": {"unit_number": unit},
                        "UpdateExpression": "SET balance_due = if_not_exists(balance_due, :zero) - :amt, last_payment_at = :now",
                        "ConditionExpression": "attribute_exists(unit_number)",
                        "ExpressionAttributeValues": {":amt": amount, ":zero": 0, ":now": now},
                    }
                },
            ]
        )
        duplicate = False
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "TransactionCanceledException":
            raise
        reasons = exc.response.get("CancellationReasons") or []
        if not reasons or reasons[0].get("Code") != "ConditionalCheckFailed":
            raise
        existing = payments_table.get_item(Key={"transaction_id": txn_id}).get("Item")
        if not existing:
            raise
        record, duplicate = existing, True

    remaining = money(balance_due - amount) if not duplicate else money(tenant.get("balance_due", 0))
    return to_jsonable({
        "ok": True,
        "transaction_id": record["transaction_id"],
        "status": record["status"],
        "amount": record["amount"],
        "payment_method": record["payment_method"],
        "method_description": record["method_description"],
        "unit_number": unit,
        "created_at": record["created_at"],
        "remaining_balance": remaining,
        "duplicate_request": duplicate,
    })
