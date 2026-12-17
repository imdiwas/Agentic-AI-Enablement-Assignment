"""Call the KEYSAI agent on AgentCore Runtime (InvokeAgentRuntime).

Uses the boto3 'bedrock-agentcore' client when the Lambda runtime's boto3 has
it, and otherwise sends the same SigV4-signed HTTPS request directly, so the
function needs no bundled dependencies.
"""

from __future__ import annotations

import hashlib
import json
import os
from urllib.parse import quote

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from botocore.exceptions import UnknownServiceError

_CONFIG = Config(connect_timeout=3, read_timeout=24, retries={"total_max_attempts": 1})
_client = None
_http = None


def runtime_session_id(session_id: str) -> str:
    """AgentCore requires session IDs of at least 33 characters."""
    if len(session_id) >= 33:
        return session_id[:256]
    return f"{session_id}-{hashlib.sha256(session_id.encode()).hexdigest()[:40]}"


def _parse(raw: bytes) -> dict:
    text = raw.decode("utf-8", errors="replace").strip()
    if text.startswith("data:"):  # streaming response: keep the last event
        events = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
        text = events[-1] if events else "{}"
    data = json.loads(text or "{}")
    if isinstance(data, str):  # some runtimes double-encode
        data = json.loads(data)
    return data


def invoke_agent(payload: dict, session_id: str, trace_header: str | None = None) -> dict:
    global _client
    arn = os.environ["AGENT_RUNTIME_ARN"]
    body = json.dumps(payload).encode("utf-8")
    sid = runtime_session_id(session_id)
    try:
        if _client is None:
            _client = boto3.client("bedrock-agentcore", config=_CONFIG)
        kwargs = dict(agentRuntimeArn=arn, runtimeSessionId=sid, qualifier="DEFAULT",
                      contentType="application/json", accept="application/json", payload=body)
        if trace_header:
            kwargs["traceId"] = trace_header[:256]
        response = _client.invoke_agent_runtime(**kwargs)
        return _parse(response["response"].read())
    except UnknownServiceError:
        return _invoke_raw(arn, sid, body, trace_header)


def _invoke_raw(arn: str, sid: str, body: bytes, trace_header: str | None) -> dict:
    global _http
    import urllib3

    region = os.environ.get("AWS_REGION", "eu-central-1")
    url = f"https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{quote(arn, safe='')}/invocations?qualifier=DEFAULT"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": sid,
    }
    if trace_header:
        headers["X-Amzn-Trace-Id"] = trace_header
    request = AWSRequest(method="POST", url=url, data=body, headers=headers)
    SigV4Auth(boto3.Session().get_credentials().get_frozen_credentials(), "bedrock-agentcore", region).add_auth(request)
    if _http is None:
        _http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=3, read=24), retries=False)
    resp = _http.request("POST", url, body=body, headers=dict(request.headers.items()))
    if resp.status >= 300:
        raise RuntimeError(f"InvokeAgentRuntime HTTP {resp.status}: {resp.data[:300]!r}")
    return _parse(resp.data)
