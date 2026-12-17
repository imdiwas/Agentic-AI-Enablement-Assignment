"""KEYSAI agent loop: one call to handle_turn() per caller utterance.

Order of operations for a turn:
1. Emergency check (patterns + Lex intent). Escalates with no model call,
   no tool call and no questions.
2. Explicit request for a person -> escalate.
3. Model loop on Bedrock Converse (Claude Haiku) with the guardrail attached.
   Tool calls go to AgentCore Gateway over MCP. Code, not the model, enforces:
   - account tools refuse until verify_tenant succeeded (and always use the
     verified unit number),
   - three failed verifications lock verification for the call,
   - after a payment or maintenance write, the record is read back from
     DynamoDB through the read tools before the model may confirm it,
   - the first reply after verification contains the caller's first name.
4. Record cost, metrics, trace and session state; log the outcome on the
   final turn of the call.
"""

from __future__ import annotations

import copy
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable

from . import prompts
from .config import Settings
from .safety import EMERGENCY_LABELS, LEX_HUMAN_CONFIDENCE, emergency_from_turn, office_status
from .state import new_session, trim_history
from .telemetry import TurnRecorder, cost_usd, current_trace_id, emit_turn_metrics, span

logger = logging.getLogger("keysai.agent")

ACCOUNT_TOOLS = {
    "process_rent_payment", "get_payment_history", "submit_maintenance_request",
    "check_maintenance_status", "get_lease_details", "initiate_lease_renewal",
}
HIDDEN_TOOLS = {"log_call_outcome"}          # called by code at the end of a call
INJECTED_ARGS = {"call_id"}                  # filled in by code, never by the model
TOOL_INTENT = {
    "process_rent_payment": "PayRent", "get_payment_history": "GetPaymentHistory",
    "submit_maintenance_request": "SubmitMaintenanceRequest", "check_maintenance_status": "CheckMaintenanceStatus",
    "get_lease_details": "GetLeaseDetails", "initiate_lease_renewal": "InitiateLeaseRenewal",
    "search_policies": "PolicyQuestion",
}
REF_KEYS = ("transaction_id", "request_id", "renewal_id")

LOCAL_TOOLS = [
    {
        "toolSpec": {
            "name": "transfer_to_human",
            "description": "Transfer the caller to a person. Use emergency=true for gas leaks, flooding, structural damage or break-ins (no questions first).",
            "inputSchema": {"json": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why the caller is being transferred."},
                    "emergency": {"type": "boolean", "description": "True for emergencies."},
                    "emergency_type": {"type": "string", "description": "gas_leak, flooding, structural_damage, break_in or other."},
                },
                "required": ["reason"],
            }},
        }
    },
    {
        "toolSpec": {
            "name": "end_call",
            "description": "End the call when the caller has nothing else.",
            "inputSchema": {"json": {
                "type": "object",
                "properties": {"summary": {"type": "string", "description": "One-sentence summary of the call."}},
                "required": ["summary"],
            }},
        }
    },
]


def _model_tool_spec(name: str, tool: dict) -> dict:
    schema = copy.deepcopy(tool["input_schema"]) or {"type": "object", "properties": {}}
    schema.setdefault("type", "object")
    props = schema.get("properties") or {}
    for key in INJECTED_ARGS & set(props):
        props.pop(key)
    if "required" in schema:
        schema["required"] = [r for r in schema["required"] if r in props]
    schema["properties"] = props
    return {"toolSpec": {"name": name, "description": tool.get("description", "")[:1000], "inputSchema": {"json": schema}}}


def _voice_clean(text: str) -> str:
    text = re.sub(r"[*_#`]+", "", text)
    text = re.sub(r"(?m)^\s*[-•]\s+", "", text)
    return " ".join(text.split())


def _guardrail_findings(trace: dict) -> tuple[list[str], list[str], bool]:
    """Return (topics, filters, input_blocked) from a Converse guardrail trace."""
    topics, filters, input_blocked = [], [], False

    def walk(node, in_input):
        nonlocal input_blocked
        if isinstance(node, dict):
            for t in (node.get("topicPolicy") or {}).get("topics", []) or []:
                if t.get("action") == "BLOCKED":
                    topics.append(t.get("name"))
                    input_blocked |= in_input
            for f in (node.get("contentPolicy") or {}).get("filters", []) or []:
                if f.get("action") == "BLOCKED":
                    filters.append(f.get("type"))
                    input_blocked |= in_input
            for key, value in node.items():
                walk(value, in_input or key == "inputAssessment")
        elif isinstance(node, list):
            for value in node:
                walk(value, in_input)

    walk((trace or {}).get("guardrail") or {}, False)
    return sorted(set(filter(None, topics))), sorted(set(filter(None, filters))), input_blocked


class KeysaiAgent:
    def __init__(self, settings: Settings, bedrock, mcp, store, ledger=None,
                 clock: Callable[[], datetime] | None = None, metrics_stream=None):
        self.s = settings
        self.bedrock = bedrock
        self.mcp = mcp
        self.store = store
        self.ledger = ledger
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.metrics_stream = metrics_stream

    # ------------------------------------------------------------ public
    def handle_turn(self, payload: dict) -> dict:
        session_id = str(payload.get("session_id") or "").strip()
        if not session_id:
            return {"reply": "Sorry, something went wrong on my side.", "action": "escalate",
                    "escalation": {"reason": "missing session id", "intent": "SystemError"}}
        text = " ".join(str(payload.get("text") or "").split())[:1000]
        hint = payload.get("intent_hint")
        try:
            confidence = float(payload.get("intent_confidence") or 0)
        except (TypeError, ValueError):
            confidence = 0.0

        session = self.store.load(session_id) or new_session(session_id)
        session["turns"] += 1
        if hint and hint not in ("FallbackIntent",) and hint not in session["intents"]:
            session["intents"].append(hint)
        rec = TurnRecorder(session["call_id"], session["turns"])

        with span("keysai.turn", call_id=session["call_id"], turn=rec.turn, intent_hint=hint):
            trace_id = current_trace_id()
            result = self._turn(session, text, hint, confidence, rec)
            result["trace_id"] = trace_id
            return self._finish(session, rec, result, trace_id)

    # ------------------------------------------------------------ turn logic
    def _turn(self, session: dict, text: str, hint: str | None, confidence: float, rec: TurnRecorder) -> dict:
        if session["status"] == "ended":
            return {"reply": prompts.GOODBYE_REPLY, "action": "complete"}
        if not text:
            return {"reply": "Sorry, I didn't catch that. Could you say it again?", "action": "continue"}

        emergency = emergency_from_turn(text, hint, confidence)
        if emergency:
            label = EMERGENCY_LABELS[emergency]
            session["messages"].append({"role": "user", "content": [{"text": text}]})
            reply = prompts.EMERGENCY_REPLY.format(label=label)
            session["messages"].append({"role": "assistant", "content": [{"text": reply}]})
            return {"reply": reply, "action": "escalate_emergency",
                    "escalation": {"emergency": True, "emergency_type": emergency, "intent": "EmergencyEscalation",
                                   "reason": f"Caller reported {label}: \"{text[:300]}\""}}

        if hint == "SpeakToHuman" and confidence >= LEX_HUMAN_CONFIDENCE:
            return {"reply": prompts.TRANSFER_REPLY, "action": "escalate",
                    "escalation": {"emergency": False, "intent": "SpeakToHuman", "reason": "Caller asked to speak with a property manager"}}

        return self._model_loop(session, text, hint, confidence, rec)

    def _model_loop(self, session: dict, text: str, hint: str | None, confidence: float, rec: TurnRecorder) -> dict:
        tools = self._tool_specs()
        local_now, office_open = office_status(self.clock(), self.s.business_timezone)
        turn_start = len(session["messages"])
        session["messages"].append({"role": "user", "content": [{"text": text}]})
        state = {"control": None, "guardrail": None, "docs": [], "verified_now": False}

        reply = None
        for _ in range(self.s.max_model_calls_per_turn):
            if rec.elapsed_ms > self.s.turn_time_budget_s * 1000:
                reply, state["control"] = prompts.TOOL_DOWN_REPLY, ("escalate", "The request took too long to complete", None)
                break
            system = [
                {"text": prompts.SYSTEM_PROMPT},
                {"text": prompts.call_context(local_now=local_now, office_open=office_open, session=session,
                                              intent_hint=hint, intent_confidence=confidence,
                                              max_verify_attempts=self.s.max_verify_attempts)},
            ]
            messages = copy.deepcopy(session["messages"])
            messages[turn_start] = {"role": "user", "content": [{"guardContent": {"text": {"text": text}}}]}
            request = {
                "modelId": self.s.model_id,
                "system": system,
                "messages": messages,
                "toolConfig": {"tools": tools},
                "inferenceConfig": {"maxTokens": self.s.max_tokens, "temperature": self.s.temperature},
            }
            if self.s.guardrail_id:
                request["guardrailConfig"] = {"guardrailIdentifier": self.s.guardrail_id,
                                              "guardrailVersion": self.s.guardrail_version, "trace": "enabled"}
            started = time.perf_counter()
            with span("keysai.model", model=self.s.model_id):
                response = self.bedrock.converse(**request)
            usage = response.get("usage") or {}
            stop = response.get("stopReason", "end_turn")
            rec.model((time.perf_counter() - started) * 1000, usage, stop,
                      cost_usd(usage.get("inputTokens", 0), usage.get("outputTokens", 0),
                               self.s.price_input_per_mtok, self.s.price_output_per_mtok))
            message = (response.get("output") or {}).get("message") or {"role": "assistant", "content": []}
            said = " ".join(b["text"] for b in message.get("content", []) if "text" in b).strip()

            if stop == "guardrail_intervened":
                topics, filters, input_blocked = _guardrail_findings(response.get("trace") or {})
                rec.guardrail_blocks += 1
                state["guardrail"] = {"blocked": True, "topics": topics, "filters": filters, "input_blocked": input_blocked}
                reply = said or prompts.GUARDRAIL_FALLBACK_REPLY
                if input_blocked or not filters:
                    session["messages"][turn_start] = {
                        "role": "user", "content": [{"text": "[The caller raised a topic I am not allowed to discuss.]"}]}
                session["messages"].append({"role": "assistant", "content": [{"text": reply}]})
                logger.info(json.dumps({"event": "guardrail_blocked", "call_id": session["call_id"], "topics": topics, "filters": filters}))
                break

            session["messages"].append(message)
            tool_uses = [b["toolUse"] for b in message.get("content", []) if "toolUse" in b]
            if stop == "tool_use" and tool_uses:
                results = [self._run_tool(session, use, rec, state) for use in tool_uses]
                session["messages"].append({"role": "user", "content": results})
                if state["control"]:
                    kind = state["control"][0]
                    reply = said or (prompts.GOODBYE_REPLY if kind == "complete" else prompts.TRANSFER_REPLY)
                    session["messages"].append({"role": "assistant", "content": [{"text": reply}]})
                    break
                continue

            reply = said or "Sorry, could you say that again?"
            break
        else:
            reply, state["control"] = prompts.TOOL_DOWN_REPLY, ("escalate", "The agent could not finish the request", None)

        reply = _voice_clean(reply)
        if state["verified_now"] and not session["greeted"]:
            first = session["tenant"]["first_name"]
            if first.lower() not in reply.lower():
                reply = f"Thanks, {first}. {reply}"
            session["greeted"] = True

        result: dict[str, Any] = {"reply": reply, "action": "continue", "guardrail": state["guardrail"],
                                  "retrieved_documents": state["docs"]}
        if state["control"]:
            kind, reason, extra = state["control"]
            result["action"] = kind
            if kind.startswith("escalate"):
                result["escalation"] = {"emergency": kind == "escalate_emergency", "reason": reason,
                                        "intent": self._primary_intent(session), **(extra or {})}
            else:
                result["summary"] = reason
        return result

    # ------------------------------------------------------------ tools
    def _tool_specs(self) -> list[dict]:
        try:
            gateway_tools = self.mcp.list_tools()
        except Exception as exc:
            logger.error("tool listing failed: %s", exc)
            gateway_tools = {}
        specs = [_model_tool_spec(name, t) for name, t in sorted(gateway_tools.items()) if name not in HIDDEN_TOOLS]
        return specs + LOCAL_TOOLS

    def _tool_result(self, tool_use_id: str, result: dict) -> dict:
        status = "success" if result.get("ok", True) else "error"
        return {"toolResult": {"toolUseId": tool_use_id, "status": status,
                               "content": [{"text": json.dumps(result, default=str)[:6000]}]}}

    def _call_gateway(self, name: str, args: dict, rec: TurnRecorder, session: dict) -> dict:
        started = time.perf_counter()
        try:
            with span(f"keysai.tool.{name}", tool=name):
                result = self.mcp.call_tool(name, args)
            ok = bool(result.get("ok", True))
            rec.tool(name, (time.perf_counter() - started) * 1000, ok, None if ok else result.get("error"))
            return result
        except Exception as exc:
            session["tool_failures"] += 1
            rec.tool(name, (time.perf_counter() - started) * 1000, False, "tool_unavailable")
            logger.error(json.dumps({"event": "tool_failed", "tool": name, "call_id": session["call_id"], "error": str(exc)[:300]}))
            return {"ok": False, "error": "tool_unavailable",
                    "message": f"The {name.replace('_', ' ')} system is unavailable right now. Do not guess or retry. "
                               "Apologize and offer to transfer the caller to a property manager."}

    def _run_tool(self, session: dict, use: dict, rec: TurnRecorder, state: dict) -> dict:
        name, tool_id = use.get("name", ""), use.get("toolUseId", "")
        args = dict(use.get("input") or {})

        if name == "transfer_to_human":
            emergency = bool(args.get("emergency"))
            reason = str(args.get("reason") or "Caller transferred to a property manager")[:300]
            extra = {"emergency_type": args.get("emergency_type")} if emergency else None
            state["control"] = ("escalate_emergency" if emergency else "escalate", reason, extra)
            rec.tool(name, 0, True)
            return self._tool_result(tool_id, {"ok": True, "status": "transferring"})
        if name == "end_call":
            state["control"] = ("complete", str(args.get("summary") or "Call completed")[:300], None)
            rec.tool(name, 0, True)
            return self._tool_result(tool_id, {"ok": True, "status": "ending"})

        if name in ACCOUNT_TOOLS and not session["verified"]:
            rec.tool(name, 0, False, "not_verified")
            return self._tool_result(tool_id, {"ok": False, "error": "not_verified",
                                               "message": "The caller is not verified. Ask for their unit number and full name and call verify_tenant first."})
        if name == "verify_tenant":
            if session["verified"]:
                return self._tool_result(tool_id, {"ok": True, "verified": True, "full_name": session["tenant"]["full_name"],
                                                   "unit_number": session["tenant"]["unit_number"], "note": "already verified"})
            if session["verify_failures"] >= self.s.max_verify_attempts:
                rec.tool(name, 0, False, "too_many_attempts")
                return self._tool_result(tool_id, {"ok": False, "error": "too_many_attempts",
                                                   "message": "Verification failed three times. Do not try again. Offer to transfer the caller to a property manager."})
        if name in ACCOUNT_TOOLS:
            args["unit_number"] = session["tenant"]["unit_number"]
        if name in {"process_rent_payment", "submit_maintenance_request", "initiate_lease_renewal"}:
            args["call_id"] = session["call_id"]

        result = self._call_gateway(name, args, rec, session)
        intent = TOOL_INTENT.get(name)
        if intent and intent not in session.setdefault("tool_intents", []):
            session["tool_intents"].append(intent)

        if name == "verify_tenant" and result.get("ok"):
            if result.get("verified"):
                session["verified"] = True
                session["tenant"] = {k: result.get(k) for k in ("tenant_id", "unit_number", "full_name", "first_name")}
                state["verified_now"] = True
                result["instruction"] = f"Greet the caller as {result.get('first_name')} in your reply."
            elif result.get("reason") != "need_full_name":
                session["verify_failures"] += 1
                result["attempts_remaining"] = max(0, self.s.max_verify_attempts - session["verify_failures"])

        if name == "process_rent_payment" and result.get("ok"):
            result = self._confirm_record(session, rec, result, "get_payment_history", "transaction_id",
                                          lambda r: r.get("payments") and abs(float(r["payments"][0]["amount"]) - float(result["amount"])) < 0.005)
        if name == "submit_maintenance_request" and result.get("ok"):
            result = self._confirm_record(session, rec, result, "check_maintenance_status", "request_id",
                                          lambda r: bool(r.get("requests")))
        if name == "search_policies" and result.get("ok"):
            state["docs"].extend(r.get("document") for r in result.get("results", []) if r.get("document"))

        for key in REF_KEYS:
            if result.get("ok") and result.get(key) and result[key] not in session["refs"]:
                session["refs"].append(result[key])
        return self._tool_result(tool_id, result)

    def _confirm_record(self, session, rec, result, reader: str, key: str, matches) -> dict:
        """Read the record back from DynamoDB before the caller is told it exists."""
        check = self._call_gateway(reader, {"unit_number": session["tenant"]["unit_number"], key: result[key]}, rec, session)
        if check.get("ok") and matches(check):
            result["verified_in_database"] = True
            return result
        logger.error(json.dumps({"event": "write_not_confirmed", "call_id": session["call_id"], key: result[key]}))
        return {"ok": False, "error": "not_confirmed",
                "message": "The change could not be confirmed in our records. Do not tell the caller it succeeded. "
                           "Apologize and offer to transfer them to a property manager."}

    # ------------------------------------------------------------ bookkeeping
    def _primary_intent(self, session: dict) -> str:
        if session.get("tool_intents"):
            return session["tool_intents"][0]
        for intent in session["intents"]:
            if intent not in ("EndConversation", "SpeakToHuman"):
                return intent
        return session["intents"][0] if session["intents"] else "General"

    def _finish(self, session: dict, rec: TurnRecorder, result: dict, trace_id: str | None) -> dict:
        action = result["action"]
        if action != "continue":
            session["status"] = "ended"
            outcome = {"complete": "resolved", "escalate": "escalated", "escalate_emergency": "emergency"}[action]
            if action == "complete" and not session["verified"] and session["verify_failures"]:
                outcome = "unverified"
            summary = (result.get("escalation") or {}).get("reason") or result.get("summary") or "Call completed"
            args = {"call_id": session["call_id"], "intent": (result.get("escalation") or {}).get("intent") or self._primary_intent(session),
                    "outcome": outcome, "summary": summary, "source": "agent"}
            if session["verified"]:
                args.update(unit_number=session["tenant"]["unit_number"], tenant_name=session["tenant"]["full_name"])
            self._call_gateway("log_call_outcome", args, rec, session)

        session["messages"] = trim_history(session["messages"], self.s.history_messages)
        self.store.save(session)

        call_totals = None
        if self.ledger is not None:
            try:
                call_totals = self.ledger.add_turn(rec, model_id=self.s.model_id, trace_id=trace_id, verified=session["verified"],
                                                   unit_number=(session["tenant"] or {}).get("unit_number") if session["verified"] else None)
            except Exception as exc:
                logger.error("call ledger update failed: %s", exc)
        emit_turn_metrics(rec, self.s.metric_namespace, action=action, model_id=self.s.model_id, trace_id=trace_id,
                          verified=session["verified"], stream=self.metrics_stream,
                          extra={"guardrail": result.get("guardrail"), "docs": result.get("retrieved_documents")})

        tenant = session["tenant"] or {}
        result.update(
            tools=rec.tools_called(),
            tenant={"verified": session["verified"], "full_name": tenant.get("full_name"), "unit_number": tenant.get("unit_number")},
            usage={
                "turn": {"input_tokens": rec.input_tokens, "output_tokens": rec.output_tokens, "model_calls": rec.model_calls,
                         "cost_usd": round(rec.cost, 8), "latency_ms": round(rec.elapsed_ms)},
                "call": call_totals or {},
            },
            turn=rec.turn,
        )
        return result
