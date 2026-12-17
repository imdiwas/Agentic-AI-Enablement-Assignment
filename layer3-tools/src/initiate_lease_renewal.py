"""Tool: initiate_lease_renewal - open a renewal offer for an eligible lease.

Rules come from lease_terms_and_conditions.md: renewal increases are capped at
5%, and a 6-month term carries a 10% short-term premium.
"""

import calendar
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from botocore.exceptions import ClientError

from common import (
    ToolError,
    business_today,
    iso,
    mask_email,
    parse_date,
    require_unit,
    stable_id,
    table,
    tool_handler,
    utc_now,
)

RENEWAL_WINDOW_DAYS = 120
MAX_INCREASE_PCT = Decimal("5")
SHORT_TERM_PREMIUM = Decimal("1.10")


def _add_months(start, months: int):
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    return start.replace(year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1]))


@tool_handler("initiate_lease_renewal")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    try:
        term = int(event.get("term_months") or 12)
    except (TypeError, ValueError):
        term = 12
    if term not in (6, 12):
        raise ToolError("invalid_term", "Renewal terms are 6 or 12 months.")

    leases = table("LEASES_TABLE")
    lease = leases.get_item(Key={"unit_number": unit}).get("Item")
    if not lease or lease.get("status") != "active":
        raise ToolError("lease_not_found", "No active lease was found for this unit.")

    end = parse_date(lease["end_date"])
    if lease.get("renewal_status") == "pending_signature":
        return {
            "ok": True,
            "already_pending": True,
            "renewal_id": lease["renewal_id"],
            "status": "pending_signature",
            "term_months": lease.get("renewal_term_months"),
            "proposed_monthly_rent": lease.get("renewal_proposed_rent"),
            "new_start_date": lease.get("renewal_new_start_date"),
            "new_end_date": lease.get("renewal_new_end_date"),
            "next_steps": "A renewal is already in progress. The agreement was emailed for e-signature.",
        }

    days_left = (end - business_today()).days
    if days_left < 0:
        raise ToolError("lease_expired", "This lease has already ended. A property manager must handle the renewal.")
    if days_left > RENEWAL_WINDOW_DAYS:
        opens = end - timedelta(days=RENEWAL_WINDOW_DAYS)
        raise ToolError(
            "too_early",
            f"Renewals open {RENEWAL_WINDOW_DAYS} days before the lease ends. This lease ends on {end.isoformat()}, so renewal opens on {opens.isoformat()}.",
        )

    pct = min(Decimal(str(lease.get("renewal_increase_pct", 3))), MAX_INCREASE_PCT)
    rent = Decimal(str(lease["monthly_rent"]))
    proposed = rent * (1 + pct / 100)
    if term == 6:
        proposed *= SHORT_TERM_PREMIUM
    proposed = proposed.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    new_start = end + timedelta(days=1)
    new_end = _add_months(new_start, term) - timedelta(days=1)
    renewal_id = stable_id("RNW", f"{unit}|{lease['end_date']}")
    tenant = table("TENANTS_TABLE").get_item(Key={"unit_number": unit}).get("Item") or {}
    email = mask_email(tenant.get("email"))

    try:
        leases.update_item(
            Key={"unit_number": unit},
            UpdateExpression=(
                "SET renewal_status = :pending, renewal_id = :rid, renewal_term_months = :term, "
                "renewal_proposed_rent = :rent, renewal_increase_pct = :pct, renewal_new_start_date = :ns, "
                "renewal_new_end_date = :ne, renewal_requested_at = :now, renewal_call_id = :cid"
            ),
            ConditionExpression="attribute_not_exists(renewal_status) OR renewal_status <> :pending",
            ExpressionAttributeValues={
                ":pending": "pending_signature",
                ":rid": renewal_id,
                ":term": term,
                ":rent": proposed,
                ":pct": pct,
                ":ns": new_start.isoformat(),
                ":ne": new_end.isoformat(),
                ":now": iso(utc_now()),
                ":cid": str(event.get("call_id") or ""),
            },
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise

    return {
        "ok": True,
        "already_pending": False,
        "renewal_id": renewal_id,
        "status": "pending_signature",
        "term_months": term,
        "current_monthly_rent": rent,
        "proposed_monthly_rent": proposed,
        "increase_pct": pct,
        "new_start_date": new_start.isoformat(),
        "new_end_date": new_end.isoformat(),
        "next_steps": (
            f"The renewal agreement will be emailed to {email or 'the email on file'} within 2 business days. "
            "Sign it electronically within 14 days to keep these terms."
        ),
    }
