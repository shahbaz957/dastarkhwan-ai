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

_AFFIRMATIVE_KEYWORDS = (
    "haan",
    "yes",
    "confirm",
    "theek hai",
    "sahi hai",
    "bilkul",
    "ہاں",
    "جی ہاں",
    "ٹھیک ہے",
    "صحیح ہے",
    "بالکل",
    "کنفرم",
    "کر دیں",
    "کر دو",
    "پکا",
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
    for pattern in _AFFIRMATIVE_PHRASES:
        if re.search(pattern, raw, re.IGNORECASE):
            return True
    if "confirm" in lowered and not any(
        w in lowered for w in ("change", "بدل", "remove", "hata", "نکال")
    ):
        return True
    return any(kw in lowered for kw in _AFFIRMATIVE_KEYWORDS)


def is_correction_during_confirmation(msg: str) -> bool:
    """True when the user wants to edit the cart while needs_confirmation is set."""
    if is_affirmative_confirmation(msg):
        return False
    lowered = normalize_user_message(msg)
    # Standalone nahi / نہیں without affirmative context => correction
    if re.search(r"\b(nahi|nahin)\b", lowered) or "نہیں" in lowered:
        if not re.search(r"نہیں\s+بس|کچھ\s+نہیں\s+بس|nothing\s+else", lowered):
            return True
    if _CORRECTION_EN.search(lowered):
        return True
    return any(w in lowered for w in _CORRECTION_UR)


def wants_confirm_route(*, needs_confirmation: bool, user_message: str, intent: str | None, llm_intent: str | None) -> bool:
    if not needs_confirmation:
        return False
    if intent == "confirm" or llm_intent in ("confirm_order", "reject_confirm"):
        return True
    return is_affirmative_confirmation(user_message)