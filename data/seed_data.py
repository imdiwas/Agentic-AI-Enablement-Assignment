"""Test data for Keystone Living.

Dates are generated relative to the day you seed, so lease-renewal windows and
due dates stay realistic whenever the project is deployed.

    python data/seed_data.py            # upsert seed data into the deployed tables
    python data/seed_data.py --reset    # also delete records created by test calls
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

TENANTS = [
    # unit, first, last, rent, balance_due, lease_end_in_days, pets
    ("305", "John", "Smith", 1200, 1200, 65, []),
    ("101", "Sarah", "Johnson", 1100, 0, 200, [{"type": "dog", "name": "Biscuit", "weight_lbs": 30}]),
    ("202", "Michael", "Brown", 1350, 0, 30, []),
    ("410", "Emily", "Davis", 1250, 1250, 150, [{"type": "cat", "name": "Miso", "weight_lbs": 9}]),
    ("508", "David", "Wilson", 1400, 1450, 95, []),
]


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def build_seed(today: date | None = None, tz: str = "America/New_York") -> dict[str, list[dict]]:
    zone = ZoneInfo(tz)
    today = today or datetime.now(zone).date()
    tenants, leases, payments = [], [], []

    for i, (unit, first, last, rent, balance, end_in, pets) in enumerate(TENANTS, start=1):
        tenant_id = f"TNT-{i:03d}"
        tenants.append({
            "unit_number": unit,
            "tenant_id": tenant_id,
            "first_name": first,
            "last_name": last,
            "full_name": f"{first} {last}",
            "email": f"{first.lower()}.{last.lower()}@example.com",
            "phone": f"+1555010{i}",
            "monthly_rent": Decimal(rent),
            "balance_due": Decimal(balance),
            "payment_methods": {
                "card_on_file": f"Visa card ending in {1230 + i}",
                "bank_account_on_file": f"checking account ending in {5670 + i}",
            },
            "status": "active",
        })

        end = today + timedelta(days=end_in)
        start = end.replace(year=end.year - 1) + timedelta(days=1)
        leases.append({
            "unit_number": unit,
            "tenant_id": tenant_id,
            "lease_id": f"LSE-{i:03d}",
            "lease_type": "12-month standard",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "monthly_rent": Decimal(rent),
            "security_deposit": Decimal(rent),
            "pets": pets,
            "parking_spaces": 1 if i % 2 else 2,
            "status": "active",
            "renewal_increase_pct": Decimal(3),
        })

        # Three previous months of on-time payments (or late for unit 508).
        month = today.replace(day=1)
        for back in range(1, 4):
            month = (month - timedelta(days=1)).replace(day=1)
            pay_day = 8 if unit == "508" and back == 1 else 2
            paid = datetime(month.year, month.month, pay_day, 10, 15, tzinfo=zone)
            payments.append({
                "transaction_id": f"TXN-S{i}{back}{month.month:02d}",
                "unit_number": unit,
                "tenant_id": tenant_id,
                "amount": Decimal(rent),
                "payment_method": "card_on_file" if back % 2 else "bank_account_on_file",
                "method_description": f"Visa card ending in {1230 + i}" if back % 2 else f"checking account ending in {5670 + i}",
                "status": "completed",
                "channel": "portal",
                "created_at": _iso(paid),
            })

    now = datetime.now(zone)
    maintenance = [
        {
            "request_id": "MNT-AC1001",
            "unit_number": "101",
            "issue_type": "hvac",
            "description": "Air conditioner is not cooling the living room",
            "urgency": "routine",
            "status": "scheduled",
            "assigned_to": "Keystone HVAC team",
            "scheduled_for": _iso((now + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)),
            "expected_response": "within 2 to 5 business days",
            "created_at": _iso(now - timedelta(days=3)),
            "updated_at": _iso(now - timedelta(days=1)),
        },
        {
            "request_id": "MNT-EL2002",
            "unit_number": "202",
            "issue_type": "electrical",
            "description": "Bedroom ceiling light fixture not working",
            "urgency": "routine",
            "status": "completed",
            "assigned_to": "Keystone maintenance",
            "completed_at": _iso(now - timedelta(days=6)),
            "notes": "Replaced the faulty light switch.",
            "expected_response": "within 2 to 5 business days",
            "created_at": _iso(now - timedelta(days=9)),
            "updated_at": _iso(now - timedelta(days=6)),
        },
        {
            "request_id": "MNT-PL3003",
            "unit_number": "305",
            "issue_type": "plumbing",
            "description": "Kitchen faucet dripping",
            "urgency": "low",
            "status": "in_progress",
            "assigned_to": "Keystone plumbing",
            "expected_response": "within 7 to 10 business days",
            "created_at": _iso(now - timedelta(days=4)),
            "updated_at": _iso(now - timedelta(days=2)),
        },
    ]
    return {"tenants": tenants, "leases": leases, "payments": payments, "maintenance": maintenance}


TABLE_KEYS = {
    "tenants": ("tenants_table", "unit_number"),
    "leases": ("leases_table", "unit_number"),
    "payments": ("payments_table", "transaction_id"),
    "maintenance": ("maintenance_table", "request_id"),
}


def _clear(table, key: str) -> int:
    count = 0
    scan = {"ProjectionExpression": "#k", "ExpressionAttributeNames": {"#k": key}}
    with table.batch_writer() as batch:
        while True:
            page = table.scan(**scan)
            for item in page.get("Items", []):
                batch.delete_item(Key={key: item[key]})
                count += 1
            if "LastEvaluatedKey" not in page:
                break
            scan["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    return count


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from _common import aws_session, tf_outputs  # noqa: E402

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete all items (including test-call records) before seeding")
    parser.add_argument("--yes", action="store_true", help="do not ask for confirmation with --reset")
    args = parser.parse_args()

    out = tf_outputs()
    ddb = aws_session().resource("dynamodb")
    seed = build_seed(tz=out.get("business_timezone", "America/New_York"))

    if args.reset:
        if not args.yes and input("Delete ALL items in the Keystone Living tables? [y/N] ").lower() != "y":
            print("Cancelled.")
            return 1
        for name in ("tenants", "leases", "payments", "maintenance"):
            out_key, key = TABLE_KEYS[name]
            print(f"  cleared {_clear(ddb.Table(out[out_key]), key)} items from {out[out_key]}")
        for out_key, key in (("call_logs_table", "call_id"), ("sessions_table", "session_id")):
            print(f"  cleared {_clear(ddb.Table(out[out_key]), key)} items from {out[out_key]}")

    for name, items in seed.items():
        table = ddb.Table(out[TABLE_KEYS[name][0]])
        with table.batch_writer() as batch:
            for item in items:
                batch.put_item(Item=item)
        print(f"  seeded {len(items):>2} items into {table.name}")
    print("Test tenants (unit / full name): " + ", ".join(f"{t['unit_number']} {t['full_name']}" for t in seed["tenants"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
