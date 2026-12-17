"""Per-call cost, CloudWatch metrics (EMF), trace context, and the call record.

- Token cost is computed per model call from Bedrock's usage numbers and the
  configured per-million-token prices.
- Each turn emits one CloudWatch Embedded Metric Format line: CloudWatch
  turns it into metrics (namespace KEYSAI) and keeps the full JSON in the
  runtime log group, where call_id and the step timeline are searchable.
- Running per-call totals are added to the CallLogs item for the call, so a
  single DynamoDB record shows the cost of one call.
"""

from __future__ import annotations

import contextlib
import json
import sys
import time
from decimal import Decimal

try:  # present in the container (ADOT); optional for local tests
    from opentelemetry import trace as _otel_trace

    _tracer = _otel_trace.get_tracer("keysai")
except Exception:  # pragma: no cover
    _otel_trace = None
    _tracer = None


def cost_usd(input_tokens: int, output_tokens: int, price_in: float, price_out: float) -> float:
    return input_tokens / 1_000_000 * price_in + output_tokens / 1_000_000 * price_out


@contextlib.contextmanager
def span(name: str, **attributes):
    if _tracer is None:
        yield None
        return
    with _tracer.start_as_current_span(name) as current:
        for key, value in attributes.items():
            if value is not None:
                current.set_attribute(key, value)
        yield current


def current_trace_id() -> str | None:
    """X-Ray formatted trace ID of the active span, if tracing is on."""
    if _otel_trace is None:
        return None
    ctx = _otel_trace.get_current_span().get_span_context()
    if not ctx or not ctx.trace_id:
        return None
    raw = format(ctx.trace_id, "032x")
    return f"1-{raw[:8]}-{raw[8:]}"


class TurnRecorder:
    """Collects the steps of one turn (model calls and tool calls)."""

    def __init__(self, call_id: str, turn: int):
        self.call_id = call_id
        self.turn = turn
        self.started = time.perf_counter()
        self.steps: list[dict] = []
        self.input_tokens = 0
        self.output_tokens = 0
        self.model_calls = 0
        self.tool_errors = 0
        self.guardrail_blocks = 0
        self.cost = 0.0

    def model(self, latency_ms: float, usage: dict, stop_reason: str, cost: float) -> None:
        self.model_calls += 1
        self.input_tokens += int(usage.get("inputTokens", 0))
        self.output_tokens += int(usage.get("outputTokens", 0))
        self.cost += cost
        self.steps.append({"type": "model", "ms": round(latency_ms), "in": usage.get("inputTokens", 0),
                           "out": usage.get("outputTokens", 0), "stop": stop_reason})

    def tool(self, name: str, latency_ms: float, ok: bool, error: str | None = None) -> None:
        if not ok and error in {"tool_unavailable", "exception"}:
            self.tool_errors += 1
        self.steps.append({"type": "tool", "name": name, "ms": round(latency_ms), "ok": ok,
                           **({"error": error} if error else {})})

    @property
    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started) * 1000

    def tools_called(self) -> list[str]:
        return [s["name"] for s in self.steps if s["type"] == "tool"]


def emit_turn_metrics(rec: TurnRecorder, namespace: str, *, action: str, model_id: str,
                      trace_id: str | None, verified: bool, extra: dict | None = None, stream=None) -> dict:
    record = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{
                "Namespace": namespace,
                "Dimensions": [["Service"]],
                "Metrics": [
                    {"Name": "InputTokens", "Unit": "Count"},
                    {"Name": "OutputTokens", "Unit": "Count"},
                    {"Name": "CostUSD", "Unit": "None"},
                    {"Name": "ModelCalls", "Unit": "Count"},
                    {"Name": "TurnLatencyMs", "Unit": "Milliseconds"},
                    {"Name": "ToolErrors", "Unit": "Count"},
                    {"Name": "GuardrailBlocks", "Unit": "Count"},
                ],
            }],
        },
        "Service": "keysai-agent",
        "InputTokens": rec.input_tokens,
        "OutputTokens": rec.output_tokens,
        "CostUSD": round(rec.cost, 8),
        "ModelCalls": rec.model_calls,
        "TurnLatencyMs": round(rec.elapsed_ms),
        "ToolErrors": rec.tool_errors,
        "GuardrailBlocks": rec.guardrail_blocks,
        "event": "turn_complete",
        "call_id": rec.call_id,
        "turn": rec.turn,
        "action": action,
        "verified": verified,
        "model_id": model_id,
        "trace_id": trace_id,
        "steps": rec.steps,
        **(extra or {}),
    }
    (stream or sys.stdout).write(json.dumps(record, default=str) + "\n")
    (stream or sys.stdout).flush()
    return record


class CallLedger:
    """Adds turn usage to the CallLogs item and returns the running totals."""

    def __init__(self, table):
        self.table = table

    def add_turn(self, rec: TurnRecorder, *, model_id: str, trace_id: str | None, verified: bool,
                 unit_number: str | None) -> dict:
        now = int(time.time())
        names = {"#tools": "tools_called", "#traces": "trace_ids"}
        values = {
            ":in": rec.input_tokens, ":out": rec.output_tokens, ":calls": rec.model_calls,
            ":cost": Decimal(str(round(rec.cost, 8))), ":one": 1, ":now": now, ":model": model_id,
            ":tools": rec.tools_called(), ":empty": [], ":exp": now + 90 * 86400, ":verified": verified,
            ":traces": [trace_id] if trace_id else [],
        }
        expression = (
            "ADD input_tokens :in, output_tokens :out, model_calls :calls, cost_usd :cost, turns :one "
            "SET last_turn_at = :now, model_id = :model, verified = :verified, expires_at = :exp, "
            "first_turn_at = if_not_exists(first_turn_at, :now), "
            "#tools = list_append(if_not_exists(#tools, :empty), :tools), "
            "#traces = list_append(if_not_exists(#traces, :empty), :traces)"
        )
        if unit_number:
            expression += ", unit_number = :unit"
            values[":unit"] = unit_number
        result = self.table.update_item(
            Key={"call_id": rec.call_id},
            UpdateExpression=expression,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
            ReturnValues="ALL_NEW",
        )["Attributes"]
        return {
            "input_tokens": int(result.get("input_tokens", 0)),
            "output_tokens": int(result.get("output_tokens", 0)),
            "model_calls": int(result.get("model_calls", 0)),
            "turns": int(result.get("turns", 0)),
            "cost_usd": float(result.get("cost_usd", 0)),
        }
