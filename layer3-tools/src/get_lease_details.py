"""Tool: get_lease_details - lease dates, rent, deposit, pets, parking, renewal status."""

from common import business_today, parse_date, require_unit, table, tool_handler

RENEWAL_WINDOW_DAYS = 120
FIELDS = (
    "lease_id", "lease_type", "start_date", "end_date", "monthly_rent", "security_deposit",
    "pets", "parking_spaces", "status", "renewal_status", "renewal_id",
    "renewal_proposed_rent", "renewal_new_end_date",
)


@tool_handler("get_lease_details")
def handler(event: dict) -> dict:
    unit = require_unit(event)
    lease = table("LEASES_TABLE").get_item(Key={"unit_number": unit}).get("Item")
    if not lease:
        return {"ok": False, "error": "lease_not_found", "message": "No lease was found for this unit."}

    days_left = (parse_date(lease["end_date"]) - business_today()).days
    details = {k: lease[k] for k in FIELDS if k in lease}
    details.update(
        ok=True,
        unit_number=unit,
        days_until_end=days_left,
        renewal_eligible=(
            lease.get("status") == "active"
            and 0 <= days_left <= RENEWAL_WINDOW_DAYS
            and lease.get("renewal_status") != "pending_signature"
        ),
        renewal_window_days=RENEWAL_WINDOW_DAYS,
    )
    return details
