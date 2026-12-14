from __future__ import annotations

from typing import Any, TypedDict


class CartItemState(TypedDict, total=False):
    item_id: str
    qty: int
    modifiers: dict[str, Any]
    selections: dict[str, Any]
    name: str
    person_label: str | None
    unit_price: int
    line_total: int


class CustomerState(TypedDict):
    name: str | None
    phone: str | None


class VerificationState(TypedDict):
    passed: bool
    mismatches: list[str]


class CoreAgentState(TypedDict):
    """Core state shape assigned in team-docs/Abdullah_Agent_Backend.md."""

    session_id: str
    messages: list[Any]
    cart: list[CartItemState]
    customer: CustomerState
    allergies: list[str]
    intent: str | None
    clarification_count: int
    needs_confirmation: bool
    verification: VerificationState
    handoff_reason: str | None


class DastarkhwanAgentState(CoreAgentState, total=False):
    """Role-doc state plus fields required by its explicitly scoped modules.

    `cart` remains the role-doc list of line items. `cart_totals` carries the
    derived amount fields internally; HTTP cart payloads are adapted separately.
    """

    channel: str
    reply_language: str | None
    input_language: str | None
    reply_text: str
    cart_totals: dict[str, int]
    needs_confirmation: bool
    order_id: str | None
    order_status: str | None
    handoff: bool
    interrupted: bool
    pending_item: str | None
    pending_qty: int | None
    llm_plan: dict[str, Any] | None
    analytics_data: dict[str, Any]
    reservation_id: str | None
    status_action: str | None
    last_order_id: str | None
    sold_out_item_id: str | None
    substitution_reason: str | None
    substitution_options: list[dict[str, Any]]
    order_type: str
    eta_minutes: int | None
    scheduled_for: str | None
    pickup_code: str | None
    start_preparing_at: str | None
    recovered_session: bool
    reconnect_event: bool
    recovery_verification_pending: bool
    order_history_start: int


def cart_as_payload(state: dict[str, Any]) -> dict[str, Any]:
    """Normalize checkpoint cart (list + cart_totals or legacy dict) for routing and HTTP."""
    cart = state.get("cart")
    totals = state.get("cart_totals") or {}
    if isinstance(cart, dict):
        return {
            "items": list(cart.get("items", [])),
            "subtotal": int(cart.get("subtotal", 0) or 0),
            "tax": int(cart.get("tax", 0) or 0),
            "total": int(cart.get("total", 0) or 0),
        }
    items = list(cart or [])
    subtotal = int(totals.get("subtotal", 0) or 0)
    tax = int(totals.get("tax", 0) or 0)
    total = int(totals.get("total", 0) or 0)
    if items and subtotal == 0 and total == 0:
        subtotal = sum(
            int(line.get("line_total", 0) or line.get("unit_price", 0) * line.get("qty", 1))
            for line in items
        )
        tax = round(subtotal * 0.05)
        total = subtotal + tax
    return {
        "items": items,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
    }


def state_for_node(state: dict[str, Any]) -> dict[str, Any]:
    """Expose the established cart/evaluation aliases to existing node tools."""
    adapted = dict(state)
    cart_payload = cart_as_payload(adapted)
    adapted["cart"] = cart_payload
    adapted["evaluation"] = adapted.get(
        "verification", adapted.get("evaluation", {"passed": False, "mismatches": []})
    )
    # Old checkpoints used `transcript`; migrate that history into `messages`.
    if not adapted.get("messages") and adapted.get("transcript"):
        adapted["messages"] = adapted["transcript"]
    return adapted


def canonicalize_update(update: dict[str, Any]) -> dict[str, Any]:
    """Store node results in the role-doc state names without changing APIs."""
    result = dict(update)
    cart = result.get("cart")
    if isinstance(cart, dict):
        result["cart"] = list(cart.get("items", []))
        result["cart_totals"] = {
            key: int(cart.get(key, 0) or 0)
            for key in ("subtotal", "tax", "total")
        }
    verification = result.pop("evaluation", None)
    if verification is not None:
        result["verification"] = verification
    if "transcript" in result:
        result["messages"] = result.pop("transcript")
    return result
