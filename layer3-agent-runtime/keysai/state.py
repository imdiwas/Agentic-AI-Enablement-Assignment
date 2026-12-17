"""Conversation state per call, stored in DynamoDB (one item per session)."""

from __future__ import annotations

import json
import time
from typing import Protocol

import boto3

SESSION_TTL_S = 24 * 3600


def new_session(session_id: str) -> dict:
    now = int(time.time())
    return {
        "session_id": session_id,
        "call_id": session_id,
        "created_at": now,
        "messages": [],
        "verified": False,
        "tenant": None,
        "verify_failures": 0,
        "greeted": False,
        "turns": 0,
        "status": "active",
        "intents": [],
        "tool_failures": 0,
        "refs": [],
    }


class SessionStore(Protocol):
    def load(self, session_id: str) -> dict | None: ...
    def save(self, session: dict) -> None: ...


class DynamoSessionStore:
    def __init__(self, table_name: str, session: boto3.Session | None = None):
        self.table = (session or boto3.Session()).resource("dynamodb").Table(table_name)

    def load(self, session_id: str) -> dict | None:
        item = self.table.get_item(Key={"session_id": session_id}, ConsistentRead=True).get("Item")
        return json.loads(item["state"]) if item else None

    def save(self, session: dict) -> None:
        now = int(time.time())
        self.table.put_item(Item={
            "session_id": session["session_id"],
            "state": json.dumps(session, default=str),
            "updated_at": now,
            "expires_at": now + SESSION_TTL_S,
        })


class MemorySessionStore:
    def __init__(self):
        self.items: dict[str, str] = {}

    def load(self, session_id: str) -> dict | None:
        raw = self.items.get(session_id)
        return json.loads(raw) if raw else None

    def save(self, session: dict) -> None:
        self.items[session["session_id"]] = json.dumps(session, default=str)


def trim_history(messages: list[dict], keep: int) -> list[dict]:
    """Keep the last `keep` messages, starting at a plain user utterance.

    Never starts on a toolResult, which would orphan it from its toolUse.
    """
    if len(messages) <= keep:
        return messages
    start = len(messages) - keep
    while start < len(messages):
        msg = messages[start]
        if msg["role"] == "user" and all("text" in block for block in msg["content"]):
            return messages[start:]
        start += 1
    return messages[-1:]
