"""Cancel placed order vs clear cart — natural language + yes after agent prompt."""

from __future__ import annotations

import re

from app.agent.cancel_phrases import (
    is_cancel_by_id,
    is_cancel_cart,
    is_cancel_question,
    is_cart_only_cancel,
    normalize_cancel_message,
)

# Cart-only clears — not placed-order cancellation.
_CART_CLEAR_NORMALIZED = frozenset(
    {
        "cancel cart",
        "clear cart",
        "cart cancel",
        "cart clear",
        "cart clear kar do",
        "cart cancel kar do",
        "cart clear kar dein",
    }
)

# Prefer cancelling a placed order when the customer means the order, not the cart.
_PLACED_ORDER_CANCEL_NORMALIZED = frozenset(
    {
        "cancel",
        "cancel order",
        "cancel my order",
        "cancel the order",
        "order cancel",
        "my order cancel",
        "cancel it",
        "cancel that",
        "cancel this",
        "yes cancel",
        "yes cancel it",
        "please cancel",
        "please cancel it",
        "go ahead",
        "yes please",
        "i want to cancel",
        "i want to cancel my order",
    }
)


_NATURAL_CANCEL_PATTERNS = (
    r"\bcancel\s+it\b",
    r"\bcancel\s+that\b",
    r"\bcancel\s+this\b",
    r"\b(yes|yeah|yep|ok|okay|sure)\b.{0,30}\bcancel\b",
    r"\bcancel\b.{0,20}\b(please|now|it|that)\b",
    r"منسوخ\s+کر",
    r"کینسل\s+کر",
    r"cancel\s+my\s+order",
)

_SHORT_CANCEL_AFFIRM = frozenset(
    {
        "yes",
        "yeah",
        "yep",
        "y",
        "ok",
        "okay",
        "sure",
        "go ahead",
        "do it",
        "cancel it",
        "yes please",
        "please",
        "haan",
        "ji",
        "جی",
        "ہاں",
    }
)


def assistant_awaiting_cancel_confirm(last_assistant: str | None) -> bool:
    if not last_assistant:
        return False
    t = last_assistant.lower()
    if "cancel" not in t:
        return False
    return (
        "ord_" in t
        or "exact phrase" in t
        or "reply with" in t
        or "process the cancellation" in t
        or "to cancel your order" in t
        or "want to cancel" in t
    )


def is_natural_cancel_request(msg: str) -> bool:
    if is_cancel_cart(msg) or is_cancel_by_id(msg):
        return True
    raw = msg.strip().lower()
    if raw in {"cancel it", "cancel that", "cancel this", "please cancel", "yes cancel"}:
        return True
    for pattern in _NATURAL_CANCEL_PATTERNS:
        if re.search(pattern, msg, re.IGNORECASE):
            return True
    return False


def is_cancel_affirmation(msg: str) -> bool:
    raw = msg.strip().lower().strip(".,!?؟")
    if raw in _SHORT_CANCEL_AFFIRM:
        return True
    return is_natural_cancel_request(msg)


def is_placed_order_cancel_intent(message: str) -> bool:
    if is_cancel_by_id(message):
        return True
    norm = normalize_cancel_message(message)
    if norm in _PLACED_ORDER_CANCEL_NORMALIZED:
        return True
    return is_natural_cancel_request(message)


def wants_clear_pending_cart(message: str, has_cart: bool) -> bool:
    if not has_cart or is_cancel_by_id(message):
        return False
    if is_placed_order_cancel_intent(message):
        return False
    if is_cart_only_cancel(message):
        return True
    norm = normalize_cancel_message(message)
    return norm in _CART_CLEAR_NORMALIZED


def should_cancel_placed_order(
    message: str,
    *,
    last_assistant: str | None,
    has_cart: bool,
    has_placed_order: bool = False,
) -> bool:
    if is_cancel_question(message):
        return False
    if wants_clear_pending_cart(message, has_cart):
        return False
    if is_cancel_by_id(message):
        return True
    if assistant_awaiting_cancel_confirm(last_assistant) and is_cancel_affirmation(message):
        return True
    if is_placed_order_cancel_intent(message) and (has_placed_order or not has_cart):
        return True
    if has_cart:
        return False
    if is_natural_cancel_request(message):
        return True
    return False