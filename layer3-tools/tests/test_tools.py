import json
from decimal import Decimal

import boto3
import pytest

import common


# ---------------------------------------------------------------- verify_tenant
@pytest.mark.parametrize("unit,name", [
    ("305", "John Smith"),
    ("unit 305", "john smith"),
    ("three oh five", "Mr. John Smith."),
    ("#305", "JOHN  SMITH"),
])
def test_verify_tenant_matches(aws, tool, unit, name):
    result = tool("verify_tenant")({"unit_number": unit, "full_name": name})
    assert result["ok"] and result["verified"]
    assert result["first_name"] == "John"
    assert result["unit_number"] == "305"


def test_verify_tenant_same_message_for_wrong_name_and_wrong_unit(aws, tool):
    wrong_name = tool("verify_tenant")({"unit_number": "305", "full_name": "Jane Doe"})
    wrong_unit = tool("verify_tenant")({"unit_number": "999", "full_name": "John Smith"})
    assert wrong_name["verified"] is False and wrong_unit["verified"] is False
    assert wrong_name["message"] == wrong_unit["message"]
    assert "full_name" not in wrong_name


def test_verify_tenant_requires_first_and_last_name(aws, tool):
    result = tool("verify_tenant")({"unit_number": "305", "full_name": "John"})
    assert result["verified"] is False and result["reason"] == "need_full_name"


# ---------------------------------------------------------------- payments
def test_payment_writes_record_and_updates_balance(aws, tool):
    result = tool("process_rent_payment")({"unit_number": "305", "amount": 1200, "payment_method": "card_on_file", "call_id": "call-1"})
    assert result["ok"] and result["transaction_id"].startswith("TXN-")
    item = aws.Table("test-Payments").get_item(Key={"transaction_id": result["transaction_id"]})["Item"]
    assert item["amount"] == Decimal("1200.00") and item["unit_number"] == "305" and item["call_id"] == "call-1"
    assert aws.Table("test-Tenants").get_item(Key={"unit_number": "305"})["Item"]["balance_due"] == Decimal("0.00")
    assert result["remaining_balance"] == 0


def test_payment_is_idempotent_per_call(aws, tool):
    pay = tool("process_rent_payment")
    first = pay({"unit_number": "305", "amount": "600", "payment_method": "card", "call_id": "call-2"})
    second = pay({"unit_number": "305", "amount": 600, "payment_method": "card_on_file", "call_id": "call-2"})
    assert first["transaction_id"] == second["transaction_id"]
    assert second["duplicate_request"] is True
    assert aws.Table("test-Tenants").get_item(Key={"unit_number": "305"})["Item"]["balance_due"] == Decimal("600.00")


@pytest.mark.parametrize("event,code", [
    ({"unit_number": "305", "amount": 1200, "payment_method": "bitcoin"}, "invalid_payment_method"),
    ({"unit_number": "305", "amount": 0, "payment_method": "card_on_file"}, "invalid_amount"),
    ({"unit_number": "305", "amount": 99999, "payment_method": "card_on_file"}, "amount_too_large"),
    ({"unit_number": "999", "amount": 100, "payment_method": "card_on_file"}, "tenant_not_found"),
    ({"unit_number": "305", "amount": "abc", "payment_method": "card_on_file"}, "invalid_amount"),
])
def test_payment_rejections(aws, tool, event, code):
    result = tool("process_rent_payment")(event)
    assert result == {"ok": False, "error": code, "message": result["message"]}


def test_fault_injection_raises(aws, tool):
    boto3.client("ssm", region_name="eu-central-1").put_parameter(
        Name="/test/fault-injection", Value=json.dumps({"process_rent_payment": "error"}), Type="String", Overwrite=True
    )
    common._fault_cache.update(at=0.0, value={})
    with pytest.raises(RuntimeError, match="Injected fault"):
        tool("process_rent_payment")({"unit_number": "305", "amount": 1200, "payment_method": "card_on_file"})
    assert not aws.Table("test-Payments").scan(
        FilterExpression="attribute_exists(call_id)"
    )["Items"]


# ---------------------------------------------------------------- payment history
def test_payment_history_latest_first(aws, tool):
    result = tool("get_payment_history")({"unit_number": "305", "limit": 2})
    assert result["ok"] and len(result["payments"]) == 2
    dates = [p["date"] for p in result["payments"]]
    assert dates == sorted(dates, reverse=True)
    assert result["balance_due"] == 1200 and result["monthly_rent"] == 1200


def test_payment_history_by_transaction_scoped_to_unit(aws, tool):
    pay = tool("process_rent_payment")({"unit_number": "305", "amount": 100, "payment_method": "card_on_file"})
    history = tool("get_payment_history")
    assert history({"unit_number": "305", "transaction_id": pay["transaction_id"]})["payments"][0]["amount"] == 100
    other = history({"unit_number": "101", "transaction_id": pay["transaction_id"]})
    assert other["ok"] is False and other["error"] == "payment_not_found"


# ---------------------------------------------------------------- maintenance
def test_submit_maintenance_request(aws, tool):
    result = tool("submit_maintenance_request")({
        "unit_number": "101", "issue_type": "Plumbing", "description": "Kitchen sink drains slowly",
        "urgency": "medium", "permission_to_enter": "yes", "call_id": "call-3",
    })
    assert result["ok"] and result["request_id"].startswith("MNT-")
    assert result["urgency"] == "routine" and result["expected_response"] == "within 2 to 5 business days"
    item = aws.Table("test-Maintenance").get_item(Key={"request_id": result["request_id"]})["Item"]
    assert item["unit_number"] == "101" and item["permission_to_enter"] is True and item["status"] == "submitted"


@pytest.mark.parametrize("description", [
    "I smell gas near the stove",
    "Water is pouring through the ceiling",
    "someone broke into my apartment",
    "the bathroom ceiling collapsed",
])
def test_submit_maintenance_refuses_emergencies(aws, tool, description):
    result = tool("submit_maintenance_request")({"unit_number": "101", "issue_type": "general", "description": description, "urgency": "urgent"})
    assert result["ok"] is False and result["error"] == "emergency_detected"
    assert aws.Table("test-Maintenance").scan(FilterExpression="unit_number = :u AND #s = :s",
        ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":u": "101", ":s": "submitted"})["Count"] == 0


def test_check_maintenance_status(aws, tool):
    check = tool("check_maintenance_status")
    assert check({"unit_number": "101", "request_id": "mnt-ac1001"})["requests"][0]["status"] == "scheduled"
    assert check({"unit_number": "202", "request_id": "MNT-AC1001"})["error"] == "request_not_found"
    latest = check({"unit_number": "202"})
    assert latest["requests"][0]["request_id"] == "MNT-EL2002"


# ---------------------------------------------------------------- lease
def test_lease_details_and_renewal_window(aws, tool):
    lease = tool("get_lease_details")
    assert lease({"unit_number": "305"})["renewal_eligible"] is True
    assert lease({"unit_number": "101"})["renewal_eligible"] is False
    assert lease({"unit_number": "999"})["error"] == "lease_not_found"


def test_initiate_lease_renewal(aws, tool):
    renew = tool("initiate_lease_renewal")
    first = renew({"unit_number": "305", "term_months": 12, "call_id": "call-4"})
    assert first["ok"] and first["renewal_id"].startswith("RNW-")
    assert first["proposed_monthly_rent"] == 1236  # 1200 + 3%
    assert "j***@example.com" in first["next_steps"]
    item = aws.Table("test-Leases").get_item(Key={"unit_number": "305"})["Item"]
    assert item["renewal_status"] == "pending_signature" and item["renewal_id"] == first["renewal_id"]
    again = renew({"unit_number": "305"})
    assert again["already_pending"] is True and again["renewal_id"] == first["renewal_id"]


def test_lease_renewal_short_term_premium_and_window(aws, tool):
    renew = tool("initiate_lease_renewal")
    six = renew({"unit_number": "202", "term_months": 6})
    assert six["proposed_monthly_rent"] == 1530  # 1350 * 1.03 * 1.10 = 1529.55
    early = renew({"unit_number": "101"})
    assert early["ok"] is False and early["error"] == "too_early"


# ---------------------------------------------------------------- call log
def test_log_call_outcome(aws, tool):
    result = tool("log_call_outcome")({"call_id": "call-5", "intent": "PayRent", "outcome": "success", "summary": "Paid rent", "unit_number": "305"})
    assert result == {"ok": True, "call_id": "call-5", "outcome": "resolved"}
    item = aws.Table("test-CallLogs").get_item(Key={"call_id": "call-5"})["Item"]
    assert item["intent"] == "PayRent" and item["unit_number"] == "305" and item["expires_at"] > 0
    assert tool("log_call_outcome")({"intent": "x", "outcome": "resolved", "summary": "y"})["error"] == "missing_call_id"


# ---------------------------------------------------------------- helpers
@pytest.mark.parametrize("text,kind", [
    ("I think there's a gas leak in my kitchen", "gas_leak"),
    ("it smells like gas in here", "gas_leak"),
    ("my apartment is flooding", "flooding"),
    ("a pipe burst under the sink", "flooding"),
    ("part of the ceiling just collapsed", "structural_damage"),
    ("we have structural damage after the storm", "structural_damage"),
    ("someone broke into my unit", "break_in"),
    ("there was a break-in last night", "break_in"),
    ("my door was kicked in", "break_in"),
])
def test_detect_emergency_positive(text, kind):
    assert common.detect_emergency(text) == kind


@pytest.mark.parametrize("text", [
    "my kitchen faucet is dripping",
    "I want to pay my rent",
    "the gas bill is too high",  # mentions gas but not a leak
    "can I break my lease early",
    "what is the late fee",
])
def test_detect_emergency_negative(text):
    assert common.detect_emergency(text) is None


def test_ids_are_readable():
    assert all(c not in "01IO" for c in common.new_id("TXN")[4:])
    assert common.stable_id("TXN", "abc") == common.stable_id("TXN", "abc")
