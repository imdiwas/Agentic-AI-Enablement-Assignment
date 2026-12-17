"""Tool: verify_tenant - match unit number + full name against the Tenants table."""

from common import ToolError, normalize_name, normalize_unit, table, tool_handler


@tool_handler("verify_tenant")
def handler(event: dict) -> dict:
    unit = normalize_unit(event.get("unit_number"))
    name = normalize_name(event.get("full_name"))
    if not unit or not name:
        raise ToolError("missing_input", "Both the unit number and the caller's full name are required.")
    if len(name.split()) < 2:
        return {
            "ok": True,
            "verified": False,
            "reason": "need_full_name",
            "message": "Ask the caller for their first and last name.",
        }

    tenant = table("TENANTS_TABLE").get_item(Key={"unit_number": unit}).get("Item")
    matched = (
        tenant is not None
        and tenant.get("status", "active") == "active"
        and normalize_name(tenant.get("full_name")) == name
    )
    if not matched:
        # Same answer whether the unit or the name is wrong, so the tool never
        # reveals who lives in a unit.
        return {
            "ok": True,
            "verified": False,
            "reason": "no_match",
            "message": "The unit number and name do not match our records.",
        }

    return {
        "ok": True,
        "verified": True,
        "tenant_id": tenant["tenant_id"],
        "unit_number": unit,
        "full_name": tenant["full_name"],
        "first_name": tenant.get("first_name") or tenant["full_name"].split()[0],
    }
