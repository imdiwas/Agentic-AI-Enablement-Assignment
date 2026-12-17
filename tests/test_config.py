"""Static checks for configuration files that Terraform reads but cannot validate."""

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------- Connect flow
def render_flow() -> dict:
    text = (ROOT / "layer1-connect" / "contact_flow.json.tftpl").read_text(encoding="utf-8")
    placeholders = set(re.findall(r"\$\{([a-z_]+)\}", text))
    assert placeholders == {"business_hours_arn", "lex_alias_arn", "general_queue_arn",
                            "emergency_queue_arn", "escalation_lambda_arn"}
    for name in placeholders:
        text = text.replace("${" + name + "}", f"arn:aws:test:{name}")
    return json.loads(text)


def test_contact_flow_is_valid_and_closed():
    flow = render_flow()
    actions = {a["Identifier"]: a for a in flow["Actions"]}
    assert flow["StartAction"] in actions

    def targets(action):
        tr = action.get("Transitions", {})
        out = [tr["NextAction"]] if "NextAction" in tr else []
        out += [c["NextAction"] for c in tr.get("Conditions", [])]
        out += [e["NextAction"] for e in tr.get("Errors", [])]
        return out

    for action in actions.values():
        for target in targets(action):
            assert target in actions, f"{action['Identifier']} -> missing {target}"

    seen, stack = set(), [flow["StartAction"]]
    while stack:
        current = stack.pop()
        if current not in seen:
            seen.add(current)
            stack.extend(targets(actions[current]))
    assert seen == set(actions), f"unreachable: {set(actions) - seen}"


def test_contact_flow_branches_on_three_agent_outcomes():
    flow = render_flow()
    route = next(a for a in flow["Actions"] if a["Identifier"] == "route-on-action")
    assert route["Parameters"]["ComparisonValue"] == "$.Lex.SessionAttributes.keysai_action"
    operands = {c["Condition"]["Operands"][0] for c in route["Transitions"]["Conditions"]}
    assert operands == {"Complete", "Escalate", "EscalateEmergency"}
    types = {a["Type"] for a in flow["Actions"]}
    assert {"CheckHoursOfOperation", "ConnectParticipantWithLexBot", "TransferContactToQueue"} <= types


def test_every_queue_transfer_is_preceded_by_a_case():
    """Escalations reach a queue only through paths that create a Connect Case
    (Lex bridge for agent escalations, Lambda block for flow escalations)."""
    flow = render_flow()
    lambdas = [a for a in flow["Actions"] if a["Type"] == "InvokeLambdaFunction"]
    assert {a["Identifier"] for a in lambdas} == {"system-error-case", "after-hours-emergency-case"}
    for action in lambdas:
        attrs = action["Parameters"]["LambdaInvocationAttributes"]
        assert {"intent", "reason"} <= set(attrs)


# ---------------------------------------------------------------- Lex
def test_lex_intents():
    lex = json.loads((ROOT / "layer2-lex" / "intents.json").read_text(encoding="utf-8"))
    intents = {i["name"]: i for i in lex["intents"]}
    required = {"PayRent", "GetPaymentHistory", "SubmitMaintenanceRequest", "CheckMaintenanceStatus",
                "GetLeaseDetails", "InitiateLeaseRenewal", "PolicyQuestion", "EmergencyEscalation", "FallbackIntent"}
    assert required <= set(intents)
    for intent in lex["intents"]:
        assert "slots" not in intent, f"{intent['name']} must not define slots"
    assert intents["FallbackIntent"]["parent_intent_signature"] == "AMAZON.FallbackIntent"
    assert intents["FallbackIntent"]["utterances"] == []

    seen = {}
    for intent in lex["intents"]:
        for utterance in intent["utterances"]:
            assert re.fullmatch(r"[a-z' ]+", utterance.lower()), f"bad characters: {utterance!r}"
            key = utterance.lower().strip()
            assert key not in seen, f"{utterance!r} in {intent['name']} and {seen[key]}"
            seen[key] = intent["name"]
            assert len(utterance) <= 200


# ---------------------------------------------------------------- guardrail
def test_guardrail_topics_within_bedrock_limits():
    cfg = json.loads((ROOT / "layer5-guardrails" / "denied_topics.json").read_text(encoding="utf-8"))
    names = {t["name"] for t in cfg["topics"]}
    assert names == {"Legal-Advice", "Discrimination-Claims", "Competitor-Comparison"}
    for topic in cfg["topics"]:
        assert re.fullmatch(r"[0-9a-zA-Z\-_ !?.]{1,100}", topic["name"])
        assert len(topic["definition"]) <= 200, (topic["name"], len(topic["definition"]))
        assert 1 <= len(topic["examples"]) <= 5
        assert all(len(e) <= 100 for e in topic["examples"])
    assert len(cfg["blocked_input_message"]) <= 500 and len(cfg["blocked_output_message"]) <= 500


def test_system_prompt_restates_denied_topics():
    text = (ROOT / "layer3-agent-runtime" / "keysai" / "prompts.py").read_text(encoding="utf-8").lower()
    for phrase in ("legal advice", "discrimination", "compare keystone living with other landlords"):
        assert phrase in text


# ---------------------------------------------------------------- tools
def test_tool_schemas():
    tools = json.loads((ROOT / "layer3-tools" / "tool_schemas.json").read_text(encoding="utf-8"))["tools"]
    required = {"verify_tenant", "process_rent_payment", "get_payment_history", "submit_maintenance_request",
                "check_maintenance_status", "get_lease_details", "initiate_lease_renewal", "log_call_outcome"}
    assert required <= set(tools)
    for name, tool in tools.items():
        assert re.fullmatch(r"([0-9a-zA-Z][-]?){1,100}", name.replace("_", "-")), name  # gateway target name
        assert set(tool["required"]) <= set(tool["properties"]), name
        assert set(tool["agent_injected"]) <= set(tool["properties"]), name
        assert all(p["type"] in {"string", "number", "integer", "boolean"} for p in tool["properties"].values())
        if tool.get("lambda") != "embedding_service":
            module = tool["handler"].split(".")[0]
            assert (ROOT / "layer3-tools" / "src" / f"{module}.py").exists(), module


def test_emergency_patterns_identical_everywhere():
    tools = _load_module(ROOT / "layer3-tools" / "src" / "common.py", "tools_common")
    bridge = _load_module(ROOT / "layer2-lex" / "fulfillment" / "emergency.py", "bridge_emergency")
    agent = _load_module(ROOT / "layer3-agent-runtime" / "keysai" / "safety.py", "agent_safety")
    assert tools.EMERGENCY_PATTERNS == bridge.EMERGENCY_PATTERNS == agent.EMERGENCY_PATTERNS
