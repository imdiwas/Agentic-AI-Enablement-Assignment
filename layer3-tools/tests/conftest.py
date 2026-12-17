import importlib
import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "layer3-tools" / "src"))
sys.path.insert(0, str(ROOT / "data"))

TABLES = {
    "TENANTS_TABLE": ("test-Tenants", "unit_number", None),
    "LEASES_TABLE": ("test-Leases", "unit_number", None),
    "PAYMENTS_TABLE": ("test-Payments", "transaction_id", "unit_number-created_at-index"),
    "MAINTENANCE_TABLE": ("test-Maintenance", "request_id", "unit_number-created_at-index"),
    "CALL_LOGS_TABLE": ("test-CallLogs", "call_id", None),
}


def create_tables(ddb):
    """Mirror of infrastructure/terraform/dynamodb.tf (keys and GSIs)."""
    for name, key, gsi in TABLES.values():
        attrs = [{"AttributeName": key, "AttributeType": "S"}]
        kwargs = {}
        if gsi:
            attrs += [
                {"AttributeName": "unit_number", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ]
            kwargs["GlobalSecondaryIndexes"] = [{
                "IndexName": gsi,
                "KeySchema": [
                    {"AttributeName": "unit_number", "KeyType": "HASH"},
                    {"AttributeName": "created_at", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }]
        ddb.create_table(
            TableName=name,
            KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
            AttributeDefinitions=attrs,
            BillingMode="PAY_PER_REQUEST",
            **kwargs,
        )


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-central-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("FAULT_PARAM", "/test/fault-injection")
    for env, (name, _, _) in TABLES.items():
        monkeypatch.setenv(env, name)
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="eu-central-1")
        create_tables(ddb)
        boto3.client("ssm", region_name="eu-central-1").put_parameter(
            Name="/test/fault-injection", Value="{}", Type="String"
        )
        from seed_data import TABLE_KEYS, build_seed

        seed = build_seed()
        names = {"tenants": "test-Tenants", "leases": "test-Leases", "payments": "test-Payments", "maintenance": "test-Maintenance"}
        for kind, items in seed.items():
            table = ddb.Table(names[kind])
            for item in items:
                table.put_item(Item=item)

        import common

        common._dynamodb = None
        common._ssm = None
        common._fault_cache.update(at=0.0, value={})
        yield ddb


@pytest.fixture
def tool():
    def load(name):
        return importlib.import_module(name).handler

    return load
