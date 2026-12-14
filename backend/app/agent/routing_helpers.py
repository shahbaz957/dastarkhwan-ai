"""Deterministic routing helpers for confirmation vs cart correction."""

from __future__ import annotations

import re


# "No, it's fine / correct" — not a cart change (must be checked before negation words).
_AFFIRMATIVE_PHRASES = (
    r"نہیں\s+بس\s+صحیح",
    r"نہیں\s+بس\s+ٹھیک",
    r"نہیں\s+صحیح",
    r"بس\s+صحیح",
    r"بس\s+ٹھیک",
    r"بس\s+یہی",
    r"صحیح\s+ہے",
    r"ٹھیک\s+ہے",
    r"بالکل\s+صحیح",
    r"کچھ\s+نہیں\s+بس",
    r"کچھ\s+بھی\s+نہیں\s+بس",
    r"nothing\s+else",
    r"no\s+changes",
    r"looks\s+good",
    r"all\s+good",
    r"that'?s\s+fine",
    r"that'?s\s+correct",
)

# Longer natural confirmations (voice/Urdu) — not exact short phrases.
_NATURAL_CONFIRM_PATTERNS = (
    r"(ہاں|جی|yes|haan|ji)\s*[,،]?\s*.{0,100}(کنفرم|تصدیق|confirm).{0,60}(کر\s*دو|کر\s*دیں|کر\s*دوں|کر\s*دے|کرو|کریں)",
    r"(ہاں|جی).{0,100}(آرڈر|ارڈر|order).{0,50}(کنفرم|confirm|تصدیق)",
    r"(ٹھیک|صحیح|theek|sahi)\s+ہے.{0,100}(کنفرم|تصدیق|confirm|آرڈر|ارڈر|order)",
    r"میں\s+تصدیق\s+کر",
    r"تصدیق\s+کر",
    r"\b(i\s+)?confirm\b.{0,40}\b(order)?\b",
    r"\b(yes|haan|ji)\b.{0,60}\b(confirm|place)\b.{0,30}\border\b",
)

_DENY_CONFIRM = re.compile(
    r"(don't|do\s+not|please\s+don't|not)\s+confirm|"
    r"کنفرم\s+مت|تصدیق\s+مت|"
    r"do\s+not\s+place",
    re.IGNORECASE,
)

_CORRECTION_EN = re.compile(
    r"\b(person\s*\d+|change|actually|instead|remove|without|no\s+mayo|hata|nikaal|cancel|wait)\b",
    re.IGNORECASE,
)

_CORRECTION_UR = (
    "بدل",
    "ہٹا",
    "نکال",
    "رکو",
    "بجائے",
    "کم مرچ",
    "تیز مرچ",
    "ختم",
    "نکال دو",
    "ہٹا دو",
)


def normalize_user_message(msg: str) -> str:
    return msg.strip().lower()


def is_affirmative_confirmation(msg: str) -> bool:
    """True when the customer is confirming the cart, not asking to change it."""
    raw = msg.strip()
    lowered = normalize_user_message(msg)
    if not lowered:
        return False
    if _DENY_CONFIRM.search(raw) or _DENY_CONFIRM.search(lowered):
        return False
    for pattern in _AFFIRMATIVE_PHRASES:
        if re.search(pattern, raw, re.IGNORECASE):
            return True
    for pattern in _NATURAL_CONFIRM_PATTERNS:
        if re.search(pattern, raw, re.IGNORECASE | re.DOTALL):
            if _is_correction_signal(msg):
                return False
            return True
    from app.agent.confirm import is_explicit_confirmation
    return is_explicit_confirmation(msg)


def _is_correction_signal(msg: str) -> bool:
    lowered = normalize_user_message(msg)
    if re.search(r"\b(nahi|nahin)\b", lowered) or "نہیں" in msg:
        if not re.search(r"نہیں\s+بس|کچھ\s+نہیں\s+بس|nothing\s+else", msg, re.IGNORECASE):
            return True
    if _CORRECTION_EN.search(lowered):
        return True
    return any(w in lowered for w in _CORRECTION_UR)


def is_correction_during_confirmation(msg: str) -> bool:
    """True when the user wants to edit the cart while needs_confirmation is set."""
    if is_affirmative_confirmation(msg):
        return False
    return _is_correction_signal(msg)


def wants_confirm_route(*, needs_confirmation: bool, user_message: str, intent: str | None, llm_intent: str | None) -> bool:
    if not needs_confirmation:
        return False
    if intent == "confirm" or llm_intent in ("confirm_order", "reject_confirm"):
        return True
    return is_affirmative_confirmation(user_message)
