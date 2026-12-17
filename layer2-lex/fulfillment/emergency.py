"""Emergency patterns for the Lex bridge.

Kept identical to layer3-agent-runtime/keysai/safety.py and
layer3-tools/src/common.py (a unit test enforces this).
"""

import re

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

LABELS = {
    "gas_leak": "a gas leak",
    "flooding": "flooding",
    "structural_damage": "structural damage",
    "break_in": "a break-in",
    "unspecified": "an emergency",
}


def detect_emergency(text):
    if not text:
        return None
    for kind, patterns in _COMPILED.items():
        if any(p.search(text) for p in patterns):
            return kind
    return None
