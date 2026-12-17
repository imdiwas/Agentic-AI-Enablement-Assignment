import importlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fulfillment"))


def lex_event(text, intent="FallbackIntent", confidence=0.9, attrs=None, mode="Text", session="0b6a4a8e-1c1e-4bd3-9a7d-3d1c0b9f2e11"):
    return {
        "sessionId": session,
        "inputTranscript": text,
        "inputMode": mode,
        "interpretations": [{"intent": {"name": intent}, "nluConfidence": confidence}],
        "sessionState": {"intent": {"name": intent, "state": "InProgress"}, "sessionAttributes": attrs or {}},
    }


@pytest.fixture
def bridge(monkeypatch):
    monkeypatch.setenv("AGENT_RUNTIME_ARN", "arn:aws:bedrock-agentcore:eu-central-1:111122223333:runtime/x")
    for mod in ("lex_bridge", "agent_client", "cases"):
        sys.modules.pop(mod, None)
    module = importlib.import_module("lex_bridge")
    calls = {"agent": [], "cases": [], "outcomes": []}

    def fake_case(**kwargs):
        calls["cases"].append(kwargs)
        return "case-123"

    monkeypatch.setattr(module, "create_escalation_case", fake_case)
    monkeypatch.setattr(module, "_log_outcome_async", lambda call_id, **kw: calls["outcomes"].append(kw))
    module.calls = calls
    return module


def use_agent(bridge, monkeypatch, response):
    def fake(payload, session_id, trace):
        bridge.calls["agent"].append(payload)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(bridge, "invoke_agent", fake)


def test_emergency_skips_agent_and_creates_case(bridge, monkeypatch, capsys):
    use_agent(bridge, monkeypatch, {"reply": "should not be used"})
    out = bridge.handler(lex_event("I smell gas in my kitchen", intent="EmergencyEscalation"), None)
    assert bridge.calls["agent"] == []
    attrs = out["sessionState"]["sessionAttributes"]
    assert out["sessionState"]["dialogAction"]["type"] == "Close"
    assert attrs["keysai_action"] == "EscalateEmergency" and attrs["case_id"] == "case-123"
    case = bridge.calls["cases"][0]
    assert case["emergency"] is True and case["tenant_name"] is None and case["intent"] == "EmergencyEscalation"
    assert "gas" in case["reason"]
    assert "emergency team" in out["messages"][0]["content"]
    metrics = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")]
    assert any(m.get("EmergencyEscalations") == 1 for m in metrics)


def test_emergency_keeps_verified_tenant_name(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {})
    attrs = {"verified": "true", "tenant_name": "John Smith", "unit_number": "305"}
    bridge.handler(lex_event("water is pouring through my ceiling", intent="SubmitMaintenanceRequest", attrs=attrs), None)
    assert bridge.calls["cases"][0]["tenant_name"] == "John Smith"


def test_low_confidence_emergency_intent_goes_to_agent(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {"reply": "How can I help?", "action": "continue"})
    out = bridge.handler(lex_event("yes", intent="EmergencyEscalation", confidence=0.45), None)
    assert len(bridge.calls["agent"]) == 1
    assert out["sessionState"]["dialogAction"]["type"] == "ElicitIntent"


def test_continue_turn_maps_attributes(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {
        "reply": "Thanks, John, you're verified.", "action": "continue",
        "tenant": {"verified": True, "full_name": "John Smith", "unit_number": "305"},
        "tools": ["verify_tenant"], "usage": {"turn": {"cost_usd": 0.0012}, "call": {"cost_usd": 0.0012}},
    })
    out = bridge.handler(lex_event("John Smith unit 305", attrs={"channel": "text"}), None)
    attrs = out["sessionState"]["sessionAttributes"]
    assert out["sessionState"]["dialogAction"]["type"] == "ElicitIntent"
    assert attrs["keysai_action"] == "Continue" and attrs["verified"] == "true" and attrs["tenant_name"] == "John Smith"
    assert attrs["keysai_tools"] == "verify_tenant" and attrs["keysai_turn"] == "1"
    assert all(isinstance(v, str) for v in attrs.values())
    assert bridge.calls["agent"][0]["intent_hint"] == "FallbackIntent"


def test_guardrail_block_is_reported(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {"reply": "I can't help with that topic.", "action": "continue",
                                    "guardrail": {"blocked": True, "topics": ["Legal-Advice"]}})
    out = bridge.handler(lex_event("can I sue my landlord"), None)
    assert out["sessionState"]["sessionAttributes"]["keysai_guardrail"] == "blocked:Legal-Advice"


def test_general_escalation_creates_case(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {"reply": "I'll connect you.", "action": "escalate",
                                    "escalation": {"reason": "Caller asked for a person", "intent": "SpeakToHuman"}})
    out = bridge.handler(lex_event("let me talk to a human", intent="SpeakToHuman"), None)
    attrs = out["sessionState"]["sessionAttributes"]
    assert attrs["keysai_action"] == "Escalate" and attrs["escalation_type"] == "general"
    assert bridge.calls["cases"][0]["emergency"] is False and bridge.calls["cases"][0]["intent"] == "SpeakToHuman"
    assert out["sessionState"]["intent"]["state"] == "Fulfilled"


def test_agent_failure_escalates_with_case(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, TimeoutError("read timeout"))
    out = bridge.handler(lex_event("what is my balance"), None)
    attrs = out["sessionState"]["sessionAttributes"]
    assert attrs["keysai_action"] == "Escalate" and "unavailable" in attrs["escalation_reason"]
    assert bridge.calls["cases"]


def test_voice_reply_uses_ssml(bridge, monkeypatch):
    use_agent(bridge, monkeypatch, {"reply": "Your payment TXN-8F3K2A is done & confirmed.", "action": "continue"})
    out = bridge.handler(lex_event("pay", mode="Speech"), None)
    msg = out["messages"][0]
    assert msg["contentType"] == "SSML"
    assert '<say-as interpret-as="characters">TXN-8F3K2A</say-as>' in msg["content"] and "&amp;" in msg["content"]


def test_runtime_session_id_length():
    import agent_client

    assert len(agent_client.runtime_session_id("short")) >= 33
    long_id = "c" * 40
    assert agent_client.runtime_session_id(long_id) == long_id


def test_connect_escalation_handler(monkeypatch):
    sys.modules.pop("connect_escalation", None)
    module = importlib.import_module("connect_escalation")
    captured = {}
    monkeypatch.setattr(module, "create_escalation_case", lambda **kw: captured.update(kw) or "case-9")
    event = {"Details": {"ContactData": {"ContactId": "abc"}, "Parameters": {"emergency": "true", "intent": "EmergencyEscalation",
                                                                            "reason": "after hours"}}}
    assert module.handler(event, None) == {"status": "created", "case_id": "case-9"}
    assert captured["emergency"] is True and captured["contact_id"] == "abc"


def test_case_fields(monkeypatch):
    sys.modules.pop("cases", None)
    cases = importlib.import_module("cases")
    monkeypatch.setenv("CASES_DOMAIN_ID", "dom")
    monkeypatch.setenv("CASE_TEMPLATE_GENERAL", "tg")
    monkeypatch.setenv("CASE_TEMPLATE_EMERGENCY", "te")
    monkeypatch.setenv("CASE_FIELD_IDS", json.dumps({"tenant_name": "f1", "intent": "f2", "escalation_reason": "f3", "unit_number": "f4"}))
    sent = {}

    class FakeCases:
        def create_case(self, **kw):
            sent.update(kw)
            return {"caseId": "c-1"}

    monkeypatch.setattr(cases, "_client", FakeCases())
    case_id = cases.create_escalation_case(emergency=True, tenant_name=None, unit_number=None, intent="EmergencyEscalation",
                                           reason="gas", contact_id="contact-1", channel="text")
    assert case_id == "c-1" and sent["templateId"] == "te" and sent["clientToken"] == "contact-1-E"
    values = {f["id"]: f["value"]["stringValue"] for f in sent["fields"]}
    assert values["f1"] == "Unverified caller" and values["f2"] == "EmergencyEscalation" and values["f3"] == "gas"
    assert values["title"].startswith("EMERGENCY")
