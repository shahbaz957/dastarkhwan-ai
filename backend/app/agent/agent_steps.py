"""Human-readable labels for LangGraph nodes (customer-facing progress)."""

from __future__ import annotations

NODE_STEP_LABELS: dict[str, str] = {
    "capture_user": "Reading your message",
    "recover": "Restoring your session",
    "recovery_verify": "Confirming saved cart",
    "router": "Understanding what you need",
    "order": "Updating your order",
    "barge_in": "Adjusting your order",
    "tools": "Calculating prices & timing",
    "verifier": "Double-checking your cart",
    "clarify": "Asking for a quick detail",
    "substitution": "Finding alternatives",
    "confirm": "Processing confirmation",
    "evaluate": "Placing your order",
    "save": "Saving order",
    "handoff": "Connecting to staff",
    "greeting": "Welcoming you",
    "unsupported": "Figuring out next step",
    "booking": "Checking table availability",
    "analytics": "Looking up insights",
    "menu": "Browsing the menu",
    "cart": "Reviewing your cart",
    "status": "Checking order status",
    "finish": "Composing reply",
}


def label_for_node(node: str) -> str:
    return NODE_STEP_LABELS.get(node, "Working on it…")