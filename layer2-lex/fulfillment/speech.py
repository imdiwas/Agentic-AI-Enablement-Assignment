"""Turn agent text into a Lex message. Voice calls get SSML so Amazon Polly
reads reference IDs (TXN-..., MNT-..., RNW-...) character by character."""

from __future__ import annotations

import re
from xml.sax.saxutils import escape

MAX_CHARS = 950
_REF = re.compile(r"\b((?:TXN|MNT|RNW)-[A-Z0-9]{4,10})\b")


def _shorten(text: str) -> str:
    text = " ".join(text.split())
    if len(text) <= MAX_CHARS:
        return text
    cut = text.rfind(". ", 0, MAX_CHARS)
    return text[: cut + 1] if cut > 200 else text[:MAX_CHARS]


def to_ssml(text: str) -> str:
    parts = []
    for i, piece in enumerate(_REF.split(_shorten(text))):
        if i % 2:  # captured reference ID
            parts.append(f'<break time="150ms"/><say-as interpret-as="characters">{escape(piece)}</say-as><break time="150ms"/>')
        else:
            parts.append(escape(piece))
    return f"<speak>{''.join(parts)}</speak>"


def lex_message(text: str, voice: bool) -> dict:
    if voice:
        return {"contentType": "SSML", "content": to_ssml(text)}
    return {"contentType": "PlainText", "content": _shorten(text)}
