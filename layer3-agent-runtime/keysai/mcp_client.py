"""MCP client for AgentCore Gateway (Streamable HTTP, JSON-RPC 2.0).

The Gateway uses AWS_IAM inbound auth, so every request is SigV4-signed with
the AgentCore Runtime execution role (service name "bedrock-agentcore").
Gateway exposes Lambda tools as "<target-name>___<tool-name>"; this client
maps them back to plain tool names for the model.
"""

from __future__ import annotations

import itertools
import json
import logging
import threading
import time
from typing import Any

import boto3
import urllib3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

logger = logging.getLogger("keysai.mcp")

PROTOCOL_VERSION = "2025-06-18"
TOOL_SEPARATOR = "___"


class MCPError(Exception):
    """Transport, protocol, or tool-execution failure."""


class GatewayMCPClient:
    def __init__(self, url: str, region: str, session: boto3.Session | None = None,
                 connect_timeout: float = 3.0, read_timeout: float = 20.0):
        if not url:
            raise ValueError("GATEWAY_URL is not set")
        self.url = url
        self.region = region
        self.session = session or boto3.Session()
        self.http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=connect_timeout, read=read_timeout), retries=False)
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._mcp_session: str | None = None
        self._protocol = PROTOCOL_VERSION
        self._initialized = False
        self._tools: dict[str, dict] = {}
        self._tools_at = 0.0

    # ------------------------------------------------------------ transport
    def _post(self, message: dict) -> dict | None:
        body = json.dumps(message).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._initialized:
            headers["MCP-Protocol-Version"] = self._protocol
        if self._mcp_session:
            headers["Mcp-Session-Id"] = self._mcp_session
        request = AWSRequest(method="POST", url=self.url, data=body, headers=headers)
        credentials = self.session.get_credentials()
        if credentials is None:
            raise MCPError("no AWS credentials available to sign the Gateway request")
        SigV4Auth(credentials.get_frozen_credentials(), "bedrock-agentcore", self.region).add_auth(request)
        try:
            resp = self.http.request("POST", self.url, body=body, headers=dict(request.headers.items()))
        except urllib3.exceptions.HTTPError as exc:
            raise MCPError(f"gateway unreachable: {exc}") from exc

        session_id = resp.headers.get("Mcp-Session-Id")
        if session_id:
            self._mcp_session = session_id
        if "id" not in message:  # notification
            return None
        if resp.status >= 400:
            raise MCPError(f"gateway HTTP {resp.status}: {resp.data[:300]!r}")
        return self._parse(resp, message["id"])

    @staticmethod
    def _parse(resp, request_id) -> dict:
        content_type = (resp.headers.get("Content-Type") or "").lower()
        text = resp.data.decode("utf-8", errors="replace")
        if "text/event-stream" in content_type:
            for line in text.splitlines():
                if line.startswith("data:"):
                    try:
                        payload = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    if payload.get("id") == request_id:
                        return payload
            raise MCPError("no JSON-RPC response found in event stream")
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise MCPError(f"invalid JSON from gateway: {text[:200]}") from exc

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        message = {"jsonrpc": "2.0", "id": next(self._ids), "method": method}
        if params is not None:
            message["params"] = params
        reply = self._post(message) or {}
        if "error" in reply:
            err = reply["error"]
            raise MCPError(f"{method} failed: {err.get('code')} {err.get('message')}")
        return reply.get("result") or {}

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            try:
                result = self._rpc("initialize", {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "keysai-agent", "version": "1.0"},
                })
                self._protocol = result.get("protocolVersion", PROTOCOL_VERSION)
                self._initialized = True
                self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
            except MCPError as exc:  # Gateway also accepts stateless calls
                logger.warning("MCP initialize failed, continuing stateless: %s", exc)
                self._initialized = True

    # ------------------------------------------------------------ tools
    def list_tools(self, max_age_s: float = 600) -> dict[str, dict]:
        """Return {plain_name: {"gateway_name", "description", "input_schema"}}."""
        if self._tools and time.time() - self._tools_at < max_age_s:
            return self._tools
        self._ensure_initialized()
        tools, cursor = {}, None
        while True:
            result = self._rpc("tools/list", {"cursor": cursor} if cursor else {})
            for tool in result.get("tools", []):
                gateway_name = tool["name"]
                plain = gateway_name.split(TOOL_SEPARATOR, 1)[-1]
                if plain.startswith("x_amz_bedrock_agentcore"):
                    continue  # built-in gateway search tool
                tools[plain] = {
                    "gateway_name": gateway_name,
                    "description": tool.get("description", ""),
                    "input_schema": tool.get("inputSchema") or {"type": "object", "properties": {}},
                }
            cursor = result.get("nextCursor")
            if not cursor:
                break
        self._tools, self._tools_at = tools, time.time()
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict:
        tools = self.list_tools()
        if name not in tools:
            raise MCPError(f"tool {name} is not registered on the gateway")
        self._ensure_initialized()
        result = self._rpc("tools/call", {"name": tools[name]["gateway_name"], "arguments": arguments})
        text = "".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        if result.get("isError"):
            raise MCPError(f"{name} failed: {text[:300]}")
        try:
            parsed = json.loads(text) if text else {}
        except json.JSONDecodeError:
            parsed = {"ok": True, "text": text}
        if isinstance(parsed, dict) and "errorMessage" in parsed and "errorType" in parsed:
            raise MCPError(f"{name} Lambda error: {parsed['errorType']}: {parsed['errorMessage'][:200]}")
        return parsed if isinstance(parsed, dict) else {"ok": True, "result": parsed}
