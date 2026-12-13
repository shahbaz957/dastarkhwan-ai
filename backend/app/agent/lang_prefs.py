"""Deterministic reply language (independent of mixed Urdu/English in user text)."""

from __future__ import annotations

import re
from typing import Any


def normalize_reply_language(value: str | None) -> str:
    if not value:
        return "ur"
    v = value.strip().lower()
    if v.startswith("en"):
        return "en"
    return "ur"


def normalize_input_language(value: str | None) -> str:
    if not value:
        return "ur"
    v = value.strip().lower()
    if v.startswith("en"):
        return "en"
    return "ur"


def wants_urdu_reply(state: dict[str, Any]) -> bool:
    rl = state.get("reply_language")
    if rl:
        return normalize_reply_language(rl) == "ur"
    msg = state.get("reply_text", "")
    if state.get("channel") == "voice":
        return True
    return bool(re.search(r"[\u0600-\u06FF]", msg))


def pick_reply(state: dict[str, Any], ur_text: str, en_text: str) -> str:
    return ur_text if wants_urdu_reply(state) else en_text