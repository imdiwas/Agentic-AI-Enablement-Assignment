"""Deterministic safety rules that run before the language model.

Emergencies are detected with patterns, not by the model, so an emergency is
escalated even if the model or a tool is slow or unavailable.
"""

from __future__ import annotations

import re
from datetime import datetime, time
from zoneinfo import ZoneInfo

# Kept identical to layer3-tools/src/common.py (a unit test enforces this).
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
_COMPILED = {k: [re.compile(p, re.IGNORECASE) for p in v] for k, v in EMERGENCY_PATTERNS.items()}

EMERGENCY_LABELS = {
    "gas_leak": "a gas leak",
    "flooding": "flooding",
    "structural_damage": "structural damage",
    "break_in": "a break-in",
    "unspecified": "an emergency",
}

# Lex must be at least this confident in EmergencyEscalation when no pattern matches.
LEX_EMERGENCY_CONFIDENCE = 0.6
LEX_HUMAN_CONFIDENCE = 0.8


def detect_emergency(text: str | None) -> str | None:
    if not text:
        return None
    for kind, patterns in _COMPILED.items():
        if any(p.search(text) for p in patterns):
            return kind
    return None


def emergency_from_turn(text: str, intent_hint: str | None, confidence: float) -> str | None:
    kind = detect_emergency(text)
    if kind:
        return kind
    if intent_hint == "EmergencyEscalation" and confidence >= LEX_EMERGENCY_CONFIDENCE:
        return "unspecified"
    return None


# Monday=0 ... Sunday=6
BUSINESS_HOURS = {0: (time(9), time(18)), 1: (time(9), time(18)), 2: (time(9), time(18)),
                  3: (time(9), time(18)), 4: (time(9), time(18)), 5: (time(10), time(16))}


def office_status(now: datetime, tz: str) -> tuple[datetime, bool]:
    local = now.astimezone(ZoneInfo(tz))
    hours = BUSINESS_HOURS.get(local.weekday())
    return local, bool(hours and hours[0] <= local.time() < hours[1])
