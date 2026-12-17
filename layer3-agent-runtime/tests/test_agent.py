import json
from decimal import Decimal

from keysai.agent import _guardrail_findings
from keysai.mcp_client import GatewayMCPClient
from keysai.state import trim_history

SID = "3f1c2b9a-0d4e-4a51-9b7e-6c8d2e1f0a11"


def turn(agent, text, hint="FallbackIntent", conf=0.5):
    return agent.handle_turn({"session_id": SID, "text": text, "intent_hint": hint, "intent_confidence": conf})


def metrics(agent):
    return [json.loads(line) for line in agent.metrics.getvalue().splitlines()]


def test_emergency_escalates_without_model_or_account_tools(make_agent, aws):
    agent = make_agent([])
    out = turn(agent, "I smell gas in my kitchen")
    assert out["action"] == "escalate_emergency"
    assert out["escalation"]["emergency_type"] == "gas_leak"
    assert "emergency team" in out["reply"] and "?" not in out["reply"]
    assert agent.model.requests == []
    assert agent.gateway.names() == ["log_call_outcome"]
    assert aws.Table("test-CallLogs").get_item(Key={"call_id": SID})["Item"]["outcome"] == "emergency"


def test_account_tools_refused_until_verified(make_agent, aws):
    agent = make_agent([
        {"tool": "process_rent_payment", "input": {"unit_number": "305", "amount": 1200, "payment_method": "card_on_file"}},
        "I need to verify you first. What's your unit number and full name?",
    ])
    out = turn(agent, "pay 1200 for unit 305 with my card", "PayRent", 0.9)
    assert "process_rent_payment" not in agent.gateway.names()
    result = agent.model.requests[1]["messages"][-1]["content"][0]["toolResult"]
    assert result["status"] == "error" and "not_verified" in result["content"][0]["text"]
    assert out["action"] == "continue" and out["tenant"]["verified"] is False
    assert aws.Table("test-Payments").scan(FilterExpression="attribute_exists(call_id)")["Count"] == 0


def test_verify_greet_and_pay_with_database_readback(make_agent, aws):
    agent = make_agent([
        {"tool": "verify_tenant", "input": {"unit_number": "305", "full_name": "John Smith"}},
        "You're verified. How can I help?",                     # model forgot the name: code adds it
        {"tool": "process_rent_payment", "input": {"unit_number": "999", "amount": 1200, "payment_method": "card_on_file"}},
        "Done. Your transaction ID is in the result.",
    ])
    first = turn(agent, "This is John Smith, unit 305")
    assert first["tenant"]["verified"] is True
    assert first["reply"].startswith("Thanks, John.")

    second = turn(agent, "Yes, pay twelve hundred with my card on file", "PayRent", 0.9)
    pay_call = [args for name, args in agent.gateway.calls if name == "process_rent_payment"][0]
    assert pay_call["unit_number"] == "305" and pay_call["call_id"] == SID     # unit forced to the verified one
    assert "get_payment_history" in agent.gateway.names()                      # read-back
    tool_result = json.loads(agent.model.requests[-1]["messages"][-1]["content"][0]["toolResult"]["content"][0]["text"])
    assert tool_result["verified_in_database"] is True
    item = aws.Table("test-Payments").get_item(Key={"transaction_id": tool_result["transaction_id"]})["Item"]
    assert item["amount"] == Decimal("1200.00") and item["unit_number"] == "305"
    assert "Thanks, John" not in second["reply"]  # greeting only once


def test_verification_locks_after_three_failures(make_agent):
    script = []
    for _ in range(3):
        script += [{"tool": "verify_tenant", "input": {"unit_number": "305", "full_name": "Jane Doe"}}, "Those details don't match."]
    script += [{"tool": "verify_tenant", "input": {"unit_number": "305", "full_name": "Jane Doe"}}, "I can transfer you."]
    agent = make_agent(script)
    for _ in range(4):
        out = turn(agent, "Jane Doe, unit 305")
    assert agent.gateway.names().count("verify_tenant") == 3
    last = agent.model.requests[-1]["messages"][-1]["content"][0]["toolResult"]
    assert "too_many_attempts" in last["content"][0]["text"]
    assert out["tenant"]["verified"] is False


def test_guardrail_block_reported_and_history_sanitized(make_agent):
    blocked = {
        "output": {"message": {"role": "assistant", "content": [{"text": "I'm sorry, I can't help with that topic."}]}},
        "stopReason": "guardrail_intervened",
        "trace": {"guardrail": {"inputAssessment": {"gr-123": {"topicPolicy": {"topics": [
            {"name": "Legal-Advice", "type": "DENY", "action": "BLOCKED"}]}}}}},
    }
    agent = make_agent([blocked])
    out = turn(agent, "Can I sue Keystone Living over my heater?")
    assert out["guardrail"] == {"blocked": True, "topics": ["Legal-Advice"], "filters": [], "input_blocked": True}
    assert out["action"] == "continue" and agent.gateway.names() == []
    request = agent.model.requests[0]
    assert request["guardrailConfig"]["guardrailIdentifier"] == "gr-123"
    assert request["messages"][-1]["content"][0]["guardContent"]["text"]["text"].startswith("Can I sue")
    stored = agent.store.load(SID)["messages"]
    assert "sue" not in json.dumps(stored).lower()
    assert metrics(agent)[-1]["GuardrailBlocks"] == 1


def test_tool_failure_is_reported_and_counted(make_agent, aws):
    gateway_agent = make_agent([
        {"tool": "verify_tenant", "input": {"unit_number": "305", "full_name": "John Smith"}},
        "Thanks, John. What can I do?",
        {"tool": "process_rent_payment", "input": {"amount": 1200, "payment_method": "card_on_file"}},
        "I'm sorry, our payment system is down. Would you like a property manager?",
    ])
    gateway_agent.gateway.fail.add("process_rent_payment")
    turn(gateway_agent, "John Smith 305")
    out = turn(gateway_agent, "pay 1200 with my card, yes go ahead", "PayRent", 0.9)
    result = gateway_agent.model.requests[-1]["messages"][-1]["content"][0]["toolResult"]
    assert result["status"] == "error" and "tool_unavailable" in result["content"][0]["text"]
    assert "TXN-" not in out["reply"]
    assert metrics(gateway_agent)[-1]["ToolErrors"] == 1


def test_transfer_creates_escalation_and_logs_outcome(make_agent, aws):
    agent = make_agent([{"tool": "transfer_to_human", "input": {"reason": "Caller wants to discuss a billing dispute"},
                         "say": "Let me connect you with a property manager."}])
    out = turn(agent, "I want to dispute a charge with a manager")
    assert out["action"] == "escalate" and out["reply"] == "Let me connect you with a property manager."
    assert out["escalation"]["reason"] == "Caller wants to discuss a billing dispute"
    log = aws.Table("test-CallLogs").get_item(Key={"call_id": SID})["Item"]
    assert log["outcome"] == "escalated"


def test_end_call_completes(make_agent):
    agent = make_agent([{"tool": "end_call", "input": {"summary": "Answered a late fee question"}}])
    out = turn(agent, "no that's all, thanks", "EndConversation", 0.95)
    assert out["action"] == "complete" and "Goodbye" in out["reply"]
    assert turn(agent, "hello?")["action"] == "complete"  # session ended


def test_policy_question_records_documents_and_cost(make_agent, aws):
    agent = make_agent([
        {"tool": "search_policies", "input": {"query": "late fee if I pay on the 10th"}},
        "Per our rent payment policy, a $50 late fee applies after the 5th.",
    ])
    out = turn(agent, "If I pay on the 10th what extra do I owe?", "PolicyQuestion", 0.8)
    assert out["retrieved_documents"] == ["rent_payment_options_and_late_fees"]
    assert out["usage"]["turn"] == {"input_tokens": 2000, "output_tokens": 100, "model_calls": 2,
                                    "cost_usd": 0.0025, "latency_ms": out["usage"]["turn"]["latency_ms"]}
    assert out["usage"]["call"]["cost_usd"] == 0.0025
    item = aws.Table("test-CallLogs").get_item(Key={"call_id": SID})["Item"]
    assert item["input_tokens"] == 2000 and item["tools_called"] == ["search_policies"]
    record = metrics(agent)[-1]
    assert record["CostUSD"] == 0.0025 and record["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "KEYSAI"


def test_model_sees_no_injected_or_hidden_tools(make_agent):
    agent = make_agent(["Hello! Please tell me your unit number and full name."])
    turn(agent, "hi")
    tools = {t["toolSpec"]["name"]: t["toolSpec"] for t in agent.model.requests[0]["toolConfig"]["tools"]}
    assert "log_call_outcome" not in tools and {"transfer_to_human", "end_call", "verify_tenant"} <= set(tools)
    assert "call_id" not in json.dumps(tools["process_rent_payment"]["inputSchema"])


def test_trim_history_never_starts_with_tool_result():
    msgs = [{"role": "user", "content": [{"text": "a"}]},
            {"role": "assistant", "content": [{"toolUse": {}}]},
            {"role": "user", "content": [{"toolResult": {}}]},
            {"role": "assistant", "content": [{"text": "b"}]},
            {"role": "user", "content": [{"text": "c"}]}]
    trimmed = trim_history(msgs, 3)
    assert trimmed[0]["content"][0] == {"text": "c"}


def test_guardrail_findings_output_only():
    topics, filters, input_blocked = _guardrail_findings({"guardrail": {"outputAssessments": {"g": [
        {"topicPolicy": {"topics": [{"name": "Competitor-Comparison", "action": "BLOCKED"}]}}]}}})
    assert topics == ["Competitor-Comparison"] and not input_blocked


class _Resp:
    def __init__(self, data, content_type):
        self.data = data.encode()
        self.headers = {"Content-Type": content_type}


def test_mcp_parses_sse_and_strips_target_prefix(monkeypatch):
    sse = 'event: message\ndata: {"jsonrpc":"2.0","id":7,"result":{"ok":1}}\n\n'
    assert GatewayMCPClient._parse(_Resp(sse, "text/event-stream"), 7)["result"] == {"ok": 1}

    client = GatewayMCPClient("https://gw.example/mcp", "eu-central-1")
    client._initialized = True
    replies = {
        "tools/list": {"tools": [{"name": "verify-tenant___verify_tenant", "description": "d", "inputSchema": {"type": "object"}},
                                 {"name": "x_amz_bedrock_agentcore_search", "description": "s"}]},
        "tools/call": {"content": [{"type": "text", "text": '{"ok": true, "verified": true}'}], "isError": False},
    }
    sent = []
    monkeypatch.setattr(client, "_rpc", lambda method, params=None: sent.append((method, params)) or replies[method])
    assert list(client.list_tools()) == ["verify_tenant"]
    assert client.call_tool("verify_tenant", {"unit_number": "305"}) == {"ok": True, "verified": True}
    assert sent[-1][1]["name"] == "verify-tenant___verify_tenant"
