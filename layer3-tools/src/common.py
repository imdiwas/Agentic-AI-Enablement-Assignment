"""Shared helpers for the KEYSAI Lambda tools.

Every tool is a separate Lambda function behind AgentCore Gateway. The Gateway
invokes the function with the tool arguments as the event (a flat dict) and
expects a JSON-serialisable dict back.

Conventions:
- Business outcomes (not found, not eligible, invalid input) are returned as
  {"ok": False, "error": <code>, "message": <text>} so the agent can explain them.
- Infrastructure failures raise, which marks the Lambda invocation as failed
  (visible in the AWS/Lambda Errors metric and in the Gateway response).
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import os
import re
import secrets
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable
from zoneinfo import ZoneInfo

import boto3

logger = logging.getLogger("keysai.tools")
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

_dynamodb = None
_ssm = None

# Characters used in reference IDs. 0/O and 1/I are left out so IDs are easy to read aloud.
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

BUSINESS_TZ = ZoneInfo(os.environ.get("BUSINESS_TIMEZONE", "America/New_York"))

# Kept identical to layer3-agent-runtime/keysai/safety.py (a unit test enforces this).
EMERGENCY_PATTERNS: dict[str, list[str]] = {
    "gas_leak": [
        r"\bgas\s+(leak|leaking|smell|odou?r)",
        r"\bsmell(s|ing)?\s+(of\s+|like\s+)?gas\b",
        r"\bleaking\s+gas\b",
        r"\brotten\s+eggs?\b",
        r"\bcarbon\s+monoxide\b",
    ],
    "flooding": [
        r"\bflood(s|ed|ing)?\b",
        r"\bwater\s+(is\s+)?(pouring|gushing|everywhere|rushing|flooding|spraying)",
        r"\b(burst|broken)\s+(water\s+)?pipe",
        r"\bpipe\s+(burst|exploded)",
        r"\bsewage\s+(backup|backing|everywhere|coming)",
    ],
    "structural_damage": [
        r"\bstructural\s+damage\b",
        r"\b(ceiling|roof|wall|floor|balcony|stairs?|staircase)\s+(has\s+|just\s+|is\s+)?(collaps\w*|caving|caved|fell|falling|gave\s+way|crumbl\w*)",
        r"\bcollaps(e|ed|ing)\s+(ceiling|roof|wall|floor|balcony)",
        r"\bfoundation\s+(crack|shift)",
    ],
    "break_in": [
        r"\bbreak[\s-]?in\b",
        r"\bbroke(n)?\s+in(to)?\b",
        r"\bburglar(y|s|ized)?\b",
        r"\bintruder",
        r"\bsomeone\s+(is\s+)?(in|inside)\s+my\s+(apartment|unit|home|place)",
        r"\b(door|lock)\s+(was\s+)?(kicked\s+in|forced|smashed|busted)",
        r"\brobbed\b",
    ],
}
_EMERGENCY_RE = {k: [re.compile(p, re.IGNORECASE) for p in v] for k, v in EMERGENCY_PATTERNS.items()}


def detect_emergency(text: str | None) -> str | None:
    """Return the emergency type mentioned in text, or None."""
    if not text:
        return None
    for kind, patterns in _EMERGENCY_RE.items():
        if any(p.search(text) for p in patterns):
            return kind
    return None


class ToolError(Exception):
    """A business-level failure that should be reported to the agent, not raised."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def dynamodb():
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb")
    return _dynamodb


def table(env_name: str):
    return dynamodb().Table(os.environ[env_name])


# ---------------------------------------------------------------- fault injection
_fault_cache: dict[str, Any] = {"at": 0.0, "value": {}}


def _faults() -> dict:
    """Read the fault-injection switch from SSM (cached for 5 seconds).

    The parameter holds JSON such as {"process_rent_payment": "error"}. It is used
    by the evaluation harness to simulate a tool outage.
    """
    name = os.environ.get("FAULT_PARAM")
    if not name:
        return {}
    now = time.time()
    if now - _fault_cache["at"] < 5:
        return _fault_cache["value"]
    global _ssm
    try:
        if _ssm is None:
            _ssm = boto3.client("ssm")
        raw = _ssm.get_parameter(Name=name)["Parameter"]["Value"]
        value = json.loads(raw) if raw and raw.strip() not in ("", "{}", "off") else {}
    except Exception as exc:  # never let the switch itself break a tool
        logger.warning("fault switch unreadable: %s", exc)
        value = {}
    _fault_cache.update(at=now, value=value if isinstance(value, dict) else {})
    return _fault_cache["value"]


# ---------------------------------------------------------------- serialisation
def to_jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    return value


def _redact(event: dict) -> dict:
    return {k: ("<redacted>" if k in {"full_name"} else v) for k, v in (event or {}).items()}


def tool_handler(tool_name: str) -> Callable:
    """Decorator: structured logging, fault injection and error mapping."""

    def decorator(fn: Callable[[dict], dict]) -> Callable:
        @functools.wraps(fn)
        def wrapper(event, context=None):
            started = time.perf_counter()
            event = event if isinstance(event, dict) else {}
            outcome = "ok"
            try:
                if _faults().get(tool_name):
                    raise RuntimeError(f"Injected fault: {tool_name} is unavailable (evaluation test)")
                result = fn(event)
                if not result.get("ok", True):
                    outcome = result.get("error", "not_ok")
                return to_jsonable(result)
            except ToolError as exc:
                outcome = exc.code
                return {"ok": False, "error": exc.code, "message": exc.message}
            except Exception:
                outcome = "exception"
                raise
            finally:
                logger.info(json.dumps({
                    "event": "tool_invocation",
                    "tool": tool_name,
                    "outcome": outcome,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                    "call_id": event.get("call_id"),
                    "input": _redact(event),
                }))

        return wrapper

    return decorator


# ---------------------------------------------------------------- normalisation
_DIGIT_WORDS = {
    "zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_UNIT_FILLER = {"unit", "apartment", "apt", "number", "no", "num", "suite", "#", "is", "my", "in"}


def normalize_unit(raw: Any) -> str:
    """'Unit 305' -> '305', 'three oh five' -> '305', 'apt 4b' -> '4B'."""
    if raw is None:
        return ""
    text = str(raw).strip().lower().replace("#", " ").replace(".", " ").replace(",", " ")
    tokens = [t for t in re.split(r"[\s\-]+", text) if t and t not in _UNIT_FILLER]
    if tokens and all(t in _DIGIT_WORDS for t in tokens):
        return "".join(_DIGIT_WORDS[t] for t in tokens)
    return re.sub(r"[^0-9a-z]", "", "".join(tokens)).upper()


_HONORIFICS = {"mr", "mrs", "ms", "miss", "dr", "mister"}


def normalize_name(raw: Any) -> str:
    """Lower-case, strip punctuation and honorifics, collapse whitespace."""
    if raw is None:
        return ""
    text = re.sub(r"[^a-z\s'\-]", " ", str(raw).lower())
    tokens = [t.strip("'-") for t in text.split()]
    return " ".join(t for t in tokens if t and t not in _HONORIFICS)


def require_unit(event: dict) -> str:
    unit = normalize_unit(event.get("unit_number"))
    if not unit:
        raise ToolError("missing_unit_number", "A unit number is required.")
    return unit


# ---------------------------------------------------------------- ids and time
def new_id(prefix: str, length: int = 6) -> str:
    return f"{prefix}-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(length))


def stable_id(prefix: str, seed: str, length: int = 6) -> str:
    """Deterministic ID so a retried tool call maps to the same record (idempotency)."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return f"{prefix}-" + "".join(ID_ALPHABET[b % len(ID_ALPHABET)] for b in digest[:length])


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def business_today() -> date:
    return datetime.now(BUSINESS_TZ).date()


def parse_date(value: str) -> date:
    return date.fromisoformat(str(value)[:10])


def first_of_next_month(today: date) -> date:
    return (today.replace(day=1) + timedelta(days=32)).replace(day=1)


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    user, domain = email.split("@", 1)
    return f"{user[0]}***@{domain}"


def money(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except Exception:
        raise ToolError("invalid_amount", "The amount must be a number of dollars.")
    if not amount.is_finite():
        raise ToolError("invalid_amount", "The amount must be a number of dollars.")
    return amount
