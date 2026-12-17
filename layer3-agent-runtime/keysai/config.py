"""Runtime settings, read once from environment variables set by Terraform."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    region: str = field(default_factory=lambda: os.environ.get("KEYSAI_REGION") or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION", "eu-central-1"))
    model_id: str = field(default_factory=lambda: os.environ.get("MODEL_ID", "eu.anthropic.claude-haiku-4-5-20251001-v1:0"))
    # USD per million tokens. Defaults: Claude Haiku 4.5 through an EU regional inference profile.
    price_input_per_mtok: float = field(default_factory=lambda: _float("PRICE_INPUT_PER_MTOK", 1.10))
    price_output_per_mtok: float = field(default_factory=lambda: _float("PRICE_OUTPUT_PER_MTOK", 5.50))
    guardrail_id: str = field(default_factory=lambda: os.environ.get("GUARDRAIL_ID", ""))
    guardrail_version: str = field(default_factory=lambda: os.environ.get("GUARDRAIL_VERSION", "DRAFT"))
    gateway_url: str = field(default_factory=lambda: os.environ.get("GATEWAY_URL", ""))
    sessions_table: str = field(default_factory=lambda: os.environ.get("SESSIONS_TABLE", ""))
    call_logs_table: str = field(default_factory=lambda: os.environ.get("CALL_LOGS_TABLE", ""))
    business_timezone: str = field(default_factory=lambda: os.environ.get("BUSINESS_TIMEZONE", "America/New_York"))
    max_tokens: int = field(default_factory=lambda: int(os.environ.get("MAX_TOKENS", "400")))
    temperature: float = field(default_factory=lambda: _float("TEMPERATURE", 0.2))
    max_model_calls_per_turn: int = field(default_factory=lambda: int(os.environ.get("MAX_MODEL_CALLS_PER_TURN", "6")))
    turn_time_budget_s: float = field(default_factory=lambda: _float("TURN_TIME_BUDGET_S", 20.0))
    max_verify_attempts: int = 3
    history_messages: int = 24
    metric_namespace: str = field(default_factory=lambda: os.environ.get("METRIC_NAMESPACE", "KEYSAI"))
