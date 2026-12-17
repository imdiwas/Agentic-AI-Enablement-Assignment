import importlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "layer3-agent-runtime"))
sys.path.insert(0, str(ROOT / "layer3-tools" / "src"))
sys.path.insert(0, str(ROOT / "data"))

_spec = importlib.util.spec_from_file_location("tools_conftest", ROOT / "layer3-tools" / "tests" / "conftest.py")
tools_conftest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tools_conftest)

SCHEMAS = json.loads((ROOT / "layer3-tools" / "tool_schemas.json").read_text())["tools"]


class FakeGateway:
    """Stands in for AgentCore Gateway: same tool names and schemas, calls the real tool code."""

    def __init__(self):
        self.calls = []
        self.fail = set()

    def list_tools(self):
        return {
            name: {
                "gateway_name": f"{name.replace('_', '-')}___{name}",
                "description": t["description"],
                "input_schema": {"type": "object", "properties": t["properties"], "required": t["required"]},
            }
            for name, t in SCHEMAS.items()
        }

    def call_tool(self, name, args):
        self.calls.append((name, dict(args)))
        if name in self.fail:
            raise RuntimeError(f"{name} Lambda error: simulated outage")
        if name == "search_policies":
            return {"ok": True, "results": [{"document": "rent_payment_options_and_late_fees", "section": "Late Fee Policy",
                                             "score": 0.71, "text": "A $50 late fee applies after the 5th."}]}
        module = importlib.import_module(SCHEMAS[name]["handler"].split(".")[0])
        return module.handler(dict(args), None)

    def names(self):
        return [c[0] for c in self.calls]


class ScriptedModel:
    """Stands in for Bedrock Converse. Each item: str (final text), dict(tool=..., input=...) or a raw response."""

    def __init__(self, script):
        self.script = list(script)
        self.requests = []

    def converse(self, **request):
        self.requests.append(request)
        if not self.script:
            raise AssertionError("model called more times than scripted")
        step = self.script.pop(0)
        usage = {"inputTokens": 1000, "outputTokens": 50, "totalTokens": 1050}
        if isinstance(step, str):
            return {"output": {"message": {"role": "assistant", "content": [{"text": step}]}}, "stopReason": "end_turn", "usage": usage}
        if "tool" in step:
            content = ([{"text": step["say"]}] if step.get("say") else []) + [
                {"toolUse": {"toolUseId": f"t{len(self.requests)}", "name": step["tool"], "input": step.get("input", {})}}]
            return {"output": {"message": {"role": "assistant", "content": content}}, "stopReason": "tool_use", "usage": usage}
        return {**step, "usage": usage}


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-central-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    for env, (name, _, _) in tools_conftest.TABLES.items():
        monkeypatch.setenv(env, name)
    monkeypatch.delenv("FAULT_PARAM", raising=False)
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="eu-central-1")
        tools_conftest.create_tables(ddb)
        from seed_data import build_seed

        names = {"tenants": "test-Tenants", "leases": "test-Leases", "payments": "test-Payments", "maintenance": "test-Maintenance"}
        for kind, items in build_seed().items():
            for item in items:
                ddb.Table(names[kind]).put_item(Item=item)
        import common

        common._dynamodb = None
        yield ddb


@pytest.fixture
def make_agent(aws):
    from keysai.agent import KeysaiAgent
    from keysai.config import Settings
    from keysai.state import MemorySessionStore
    from keysai.telemetry import CallLedger

    def build(script, gateway=None):
        gateway = gateway or FakeGateway()
        model = ScriptedModel(script)
        settings = Settings(guardrail_id="gr-123", guardrail_version="1", model_id="test-haiku",
                            price_input_per_mtok=1.0, price_output_per_mtok=5.0)
        metrics = io.StringIO()
        agent = KeysaiAgent(settings, model, gateway, MemorySessionStore(), CallLedger(aws.Table("test-CallLogs")),
                            metrics_stream=metrics)
        agent.gateway, agent.model, agent.metrics = gateway, model, metrics
        return agent

    return build
