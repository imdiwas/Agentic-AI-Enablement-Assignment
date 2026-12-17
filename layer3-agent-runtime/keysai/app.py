"""AgentCore Runtime entrypoint (HTTP protocol: POST /invocations, GET /ping on port 8080)."""

from __future__ import annotations

import logging
import os

import boto3
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from botocore.config import Config

from .agent import KeysaiAgent
from .config import Settings
from .mcp_client import GatewayMCPClient
from .state import DynamoSessionStore
from .telemetry import CallLedger

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger("keysai.app")

app = BedrockAgentCoreApp()
_agent: KeysaiAgent | None = None


def build_agent() -> KeysaiAgent:
    settings = Settings()
    session = boto3.Session(region_name=settings.region)
    bedrock = session.client("bedrock-runtime", config=Config(connect_timeout=3, read_timeout=20,
                                                                retries={"mode": "standard", "max_attempts": 3}))
    ledger = CallLedger(session.resource("dynamodb").Table(settings.call_logs_table)) if settings.call_logs_table else None
    return KeysaiAgent(
        settings=settings,
        bedrock=bedrock,
        mcp=GatewayMCPClient(settings.gateway_url, settings.region, session=session),
        store=DynamoSessionStore(settings.sessions_table, session=session),
        ledger=ledger,
    )


@app.entrypoint
def invoke(payload, context=None):
    global _agent
    if _agent is None:
        _agent = build_agent()
    payload = dict(payload or {})
    if not payload.get("session_id") and context is not None and getattr(context, "session_id", None):
        payload["session_id"] = context.session_id
    try:
        return _agent.handle_turn(payload)
    except Exception:
        logger.exception("turn failed")
        return {
            "reply": "I'm sorry, I'm having trouble right now. Let me connect you with a property manager.",
            "action": "escalate",
            "escalation": {"emergency": False, "reason": "KEYSAI agent error", "intent": payload.get("intent_hint") or "Unknown"},
        }


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "8080")))
