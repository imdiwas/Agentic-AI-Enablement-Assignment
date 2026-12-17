"""Lex V2 fulfillment Lambda: connects Lex to the KEYSAI agent on AgentCore Runtime.

Every intent has a fulfillment code hook and no slots. For each caller turn:

1. EmergencyEscalation (or an emergency phrase) -> escalate at once, no agent
   call, no questions. This path does not depend on the LLM being available.
2. Otherwise send the utterance and Lex's intent guess to the agent.
3. Map the agent's action to a Lex dialog action and session attributes:
     continue           -> ElicitIntent (keep talking)
     complete           -> Close, keysai_action=Complete
     escalate           -> Close, keysai_action=Escalate          (+ Connect Case)
     escalate_emergency -> Close, keysai_action=EscalateEmergency (+ Connect Case)
   The contact flow branches on keysai_action.
"""

from __future__ import annotations

import json
import logging
import os
import time

import boto3

from agent_client import invoke_agent
from cases import create_escalation_case
from emergency import LABELS, detect_emergency
from metrics import emit
from speech import lex_message

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

LEX_EMERGENCY_CONFIDENCE = 0.6
FLOW_ACTIONS = {
    "continue": "Continue",
    "complete": "Complete",
    "escalate": "Escalate",
    "escalate_emergency": "EscalateEmergency",
}
EMERGENCY_REPLY = (
    "I understand this is {label}. I'm connecting you to our emergency team right now. "
    "If anyone is in danger, hang up and call 9 1 1."
)
AGENT_DOWN_REPLY = "I'm sorry, I'm having trouble with my systems right now. Let me connect you with a property manager."
_lambda = None


def _confidence(event: dict, intent: str) -> float:
    for interp in event.get("interpretations") or []:
        if (interp.get("intent") or {}).get("name") == intent:
            score = interp.get("nluConfidence")
            if isinstance(score, dict):
                score = score.get("score")
            try:
                return float(score)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def _log_outcome_async(call_id: str, **fields) -> None:
    """Record the call outcome via the log_call_outcome tool Lambda (fire and forget)."""
    global _lambda
    name = os.environ.get("LOG_CALL_OUTCOME_FUNCTION")
    if not name:
        return
    try:
        if _lambda is None:
            _lambda = boto3.client("lambda")
        _lambda.invoke(FunctionName=name, InvocationType="Event",
                       Payload=json.dumps({"call_id": call_id, "source": "lex_bridge", **fields}).encode())
    except Exception as exc:
        logger.warning("log_call_outcome async invoke failed: %s", exc)


def _respond(intent: str, attrs: dict, text: str, voice: bool, close: bool) -> dict:
    state = {"sessionAttributes": {k: str(v) for k, v in attrs.items() if v is not None}}
    if close:
        state["dialogAction"] = {"type": "Close"}
        state["intent"] = {"name": intent, "state": "Fulfilled"}
    else:
        state["dialogAction"] = {"type": "ElicitIntent"}
    return {"sessionState": state, "messages": [lex_message(text, voice)]}


def handler(event, context):
    started = time.perf_counter()
    session_id = event.get("sessionId", "")
    state = event.get("sessionState") or {}
    intent = (state.get("intent") or {}).get("name", "FallbackIntent")
    attrs = dict(state.get("sessionAttributes") or {})
    text = (event.get("inputTranscript") or "").strip()
    voice = event.get("inputMode") == "Speech"
    channel = attrs.get("channel") or ("voice" if voice else "text")
    contact_id = attrs.get("contact_id") or session_id
    confidence = _confidence(event, intent)
    turn = int(attrs.get("keysai_turn", "0") or 0) + 1
    attrs.update(keysai_turn=turn, keysai_tools="", keysai_guardrail="", keysai_docs="")

    emergency = detect_emergency(text)
    if not emergency and intent == "EmergencyEscalation" and confidence >= LEX_EMERGENCY_CONFIDENCE:
        emergency = "unspecified"

    if emergency:
        reason = f"Caller reported {LABELS[emergency]}: \"{text[:300]}\""
        result = {"reply": EMERGENCY_REPLY.format(label=LABELS[emergency]), "action": "escalate_emergency",
                  "escalation": {"emergency": True, "emergency_type": emergency, "reason": reason, "intent": "EmergencyEscalation"},
                  "tenant": {"verified": attrs.get("verified") == "true", "full_name": attrs.get("tenant_name") or None,
                             "unit_number": attrs.get("unit_number") or None}}
        _log_outcome_async(contact_id, intent="EmergencyEscalation", outcome="emergency", summary=reason,
                           tenant_name=attrs.get("tenant_name"), unit_number=attrs.get("unit_number"))
        source = "bridge"
    else:
        payload = {
            "session_id": contact_id,
            "text": text,
            "intent_hint": intent,
            "intent_confidence": confidence,
            "channel": channel,
            "caller_phone": attrs.get("caller_phone"),
        }
        try:
            result = invoke_agent(payload, contact_id, os.environ.get("_X_AMZN_TRACE_ID"))
            source = "agent"
        except Exception as exc:
            logger.exception("agent invocation failed")
            emit({"AgentInvokeErrors": 1}, session_id=contact_id, error=type(exc).__name__)
            result = {"reply": AGENT_DOWN_REPLY, "action": "escalate",
                      "escalation": {"emergency": False, "reason": f"KEYSAI agent unavailable ({type(exc).__name__})", "intent": intent}}
            source = "bridge_fallback"

    action = result.get("action", "continue")
    if action not in FLOW_ACTIONS:
        action = "continue"
    tenant = result.get("tenant") or {}
    if tenant.get("verified"):
        attrs.update(verified="true", tenant_name=tenant.get("full_name"), unit_number=tenant.get("unit_number"))
    attrs["keysai_action"] = FLOW_ACTIONS[action]
    attrs["keysai_tools"] = ",".join(result.get("tools") or [])
    attrs["keysai_docs"] = ",".join(result.get("retrieved_documents") or [])
    guardrail = result.get("guardrail") or {}
    if guardrail.get("blocked"):
        attrs["keysai_guardrail"] = "blocked:" + "|".join(guardrail.get("topics") or guardrail.get("filters") or ["policy"])
    usage = result.get("usage") or {}
    if usage:
        attrs["keysai_turn_cost_usd"] = f"{usage.get('turn', {}).get('cost_usd', 0):.6f}"
        attrs["keysai_call_cost_usd"] = f"{usage.get('call', {}).get('cost_usd', 0):.6f}"
    if result.get("trace_id"):
        attrs["keysai_trace_id"] = result["trace_id"]

    if action in ("escalate", "escalate_emergency"):
        esc = result.get("escalation") or {}
        is_emergency = action == "escalate_emergency"
        attrs.update(escalation_reason=esc.get("reason", ""), escalation_intent=esc.get("intent") or intent,
                     escalation_type="emergency" if is_emergency else "general")
        try:
            attrs["case_id"] = create_escalation_case(
                emergency=is_emergency,
                tenant_name=attrs.get("tenant_name") if attrs.get("verified") == "true" else None,
                unit_number=attrs.get("unit_number") if attrs.get("verified") == "true" else None,
                intent=esc.get("intent") or intent,
                reason=esc.get("reason") or "Escalated by KEYSAI",
                contact_id=contact_id,
                channel=channel,
                emergency_type=esc.get("emergency_type"),
                summary=esc.get("summary"),
            )
        except Exception as exc:  # the transfer must still happen
            logger.exception("case creation failed")
            attrs["case_id"] = ""
            attrs["case_error"] = type(exc).__name__
        emit({"Escalations": 1, "EmergencyEscalations": int(is_emergency), "CaseFailures": int(not attrs["case_id"])},
             session_id=contact_id, intent=attrs["escalation_intent"], case_id=attrs["case_id"])

    latency = (time.perf_counter() - started) * 1000
    emit({"BridgeLatencyMs": round(latency)}, session_id=contact_id, turn=turn, lex_intent=intent,
         confidence=confidence, action=attrs["keysai_action"], source=source, input_mode=event.get("inputMode"))
    return _respond(intent, attrs, result.get("reply") or "Sorry, could you say that again?", voice,
                    close=action != "continue")
