"""Tool-calling ordering agent (Phase 1): menu → cart → confirm."""

from __future__ import annotations

import os
from typing import Any, Callable, Iterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from sqlalchemy.orm import Session

from app.agent.lang_prefs import normalize_reply_language
from app.agent.llm import get_llm
from app.agent.ordering_session import load_ordering_session, save_ordering_session
from app.agent.ordering_tools import OrderingContext, build_ordering_tools
from app.services.confirm_order import EMPTY_CART


def ordering_agent_enabled() -> bool:
    value = os.getenv("ORDERING_AGENT", "toolcalling").strip().lower()
    return value in ("toolcalling", "tools", "1", "true", "yes", "on")


def _system_prompt(reply_language: str) -> str:
    lang = normalize_reply_language(reply_language)
    if lang == "en":
        lang_rule = (
            "Reply in clear natural English only (no Urdu script). "
            "A short 'Assalam-o-alaikum' greeting is optional; never answer a menu question with only a welcome."
        )
    else:
        lang_rule = "Reply in Urdu script (اردو). Keep replies concise and spoken-friendly."

    return (
        "You are Dastarkhwan AI, a table-side ordering companion for a Pakistani restaurant.\n"
        f"{lang_rule}\n"
        "You MUST use tools for menu facts, cart changes, and placing orders. Never invent prices or item names.\n"
        "When the customer asks what a deal includes, call search_menu or get_menu_item and explain from the "
        "slots/choices in the tool JSON (required vs optional slots, price_delta surcharges).\n"
        "If the user greets AND asks for the menu in one message, call list_menu (or search_menu) and answer the menu request.\n"
        "If add_item returns clarify, ask the clarification question — do not guess.\n"
        "When the customer wants to change an order they already placed, call begin_order_edit first "
        "(then update_item/add_item). confirm_order must update that same order — never create a duplicate.\n"
        "Only call confirm_order when the customer clearly confirms and the cart is non-empty.\n"
        "After confirm_order succeeds, tell them the order_id (unchanged on edits), total, and ETA.\n"
        "For long menu lists use Markdown: section headings (**Mains**), bullet lines (- item — Rs price), blank lines between sections.\n"
        "Use tools for cancel/status, reservations (set_customer then book_reservation), staff handoff, "
        "scheduled pickup (set_scheduled_pickup), allergies (set_allergies), verify_cart, recover_session_cart, "
        "substitute_item, query_analytics, and report_complaint.\n"
        "Keep replies short unless the customer asked for the full menu."
    )


def run_ordering_turn(
    db: Session,
    *,
    session_id: str,
    message: str,
    channel: str = "web",
    reply_language: str | None = "en",
    on_step: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """
    Run one customer turn. Returns a chat-compatible response dict.
    on_step(id, label) is optional for WebSocket progress.
    """
    def step(step_id: str, label: str) -> None:
        if on_step:
            on_step(step_id, label)

    blob = load_ordering_session(db, session_id)
    ctx = OrderingContext(
        db=db,
        session_id=session_id,
        channel=channel or "web",
        state=blob,
    )
    ctx.last_order_id = blob.get("last_order_id") or blob.get("order_id")
    ctx.last_order_status = blob.get("order_status")
    tools = build_ordering_tools(ctx)
    tools_by_name = {t.name: t for t in tools}

    history = list(blob.get("messages") or [])
    lc_messages: list[Any] = [SystemMessage(content=_system_prompt(reply_language or "en"))]
    for turn in history[-12:]:
        role = turn.get("role")
        content = turn.get("content") or ""
        if role == "user":
            lc_messages.append(HumanMessage(content=content))
        elif role == "assistant":
            lc_messages.append(AIMessage(content=content))

    lc_messages.append(HumanMessage(content=message))
    step("thinking", "Understanding what you need")

    llm = get_llm(temperature=0.0).bind_tools(tools)
    reply_text = ""
    max_iters = 6

    for _ in range(max_iters):
        ai: AIMessage = llm.invoke(lc_messages)  # type: ignore[assignment]
        lc_messages.append(ai)
        tool_calls = getattr(ai, "tool_calls", None) or []
        if not tool_calls:
            reply_text = (ai.content or "").strip() if isinstance(ai.content, str) else str(ai.content or "")
            break

        for call in tool_calls:
            name = call.get("name") or ""
            args = call.get("args") or {}
            call_id = call.get("id") or name
            step("tool", f"Using {name.replace('_', ' ')}")
            tool = tools_by_name.get(name)
            if tool is None:
                result = f'{{"ok": false, "error": "Unknown tool {name}"}}'
            else:
                try:
                    result = tool.invoke(args)
                except Exception as exc:
                    result = _safe_tool_error(exc)
            if not isinstance(result, str):
                result = str(result)
            lc_messages.append(ToolMessage(content=result, tool_call_id=call_id))
    else:
        # exhausted tool loop — ask model for a final spoken reply without tools
        step("reply", "Composing reply")
        final = get_llm(temperature=0.0).invoke(
            lc_messages
            + [
                HumanMessage(
                    content="Give the customer a short final reply now based on the tool results. No more tools."
                )
            ]
        )
        reply_text = (final.content or "").strip() if isinstance(final.content, str) else str(final.content or "")

    if not reply_text:
        reply_text = _fallback_reply(ctx, reply_language or "en")

    step("reply", "Composing reply")

    # Persist transcript + cart
    history.append({"role": "user", "content": message})
    history.append({"role": "assistant", "content": reply_text})
    blob["messages"] = history[-40:]
    blob["cart"] = ctx.cart
    blob["editing_order_id"] = ctx.state.get("editing_order_id")
    blob["scheduled_for"] = ctx.state.get("scheduled_for")
    blob["allergies"] = ctx.state.get("allergies") or []
    blob["handoff"] = bool(ctx.state.get("handoff"))
    blob["handoff_reason"] = ctx.state.get("handoff_reason")
    blob["handoff_id"] = ctx.state.get("handoff_id")
    blob["recovery_verification_pending"] = bool(ctx.state.get("recovery_verification_pending"))
    blob["recovered_session"] = bool(ctx.state.get("recovered_session"))
    if ctx.last_order_id and not blob.get("editing_order_id") and not (blob.get("cart") or {}).get("items"):
        blob["order_id"] = ctx.last_order_id
        blob["order_status"] = ctx.last_order_status
        blob["last_order_id"] = ctx.last_order_id
        blob["needs_confirmation"] = False
        blob["cart"] = dict(EMPTY_CART)
    elif ctx.state.get("editing_order_id"):
        blob["needs_confirmation"] = bool((blob.get("cart") or {}).get("items"))
    else:
        blob["order_id"] = None
        blob["order_status"] = None
        blob["needs_confirmation"] = bool((blob.get("cart") or {}).get("items"))
    save_ordering_session(db, session_id, blob)

    cart = blob.get("cart") or dict(EMPTY_CART)
    return {
        "session_id": session_id,
        "reply_text": reply_text,
        "cart": cart,
        "needs_confirmation": bool(blob.get("needs_confirmation")),
        "order_id": blob.get("order_id"),
        "order_status": blob.get("order_status"),
        "handoff": bool(blob.get("handoff")),
        "handoff_reason": blob.get("handoff_reason"),
        "clarification_count": 0,
        "eta_minutes": blob.get("eta_minutes"),
        "scheduled_for": blob.get("scheduled_for"),
        "recovered_session": bool(blob.get("recovered_session")),
        "evaluation": {"passed": True, "mismatches": []},
    }


def iter_ordering_steps(
    db: Session,
    **kwargs: Any,
) -> Iterator[tuple[str, Any]]:
    """Yield (\"step\", {id,label,status}) then (\"final\", response) for WebSocket UI."""
    steps: list[tuple[str, str]] = []

    def on_step(step_id: str, label: str) -> None:
        steps.append((step_id, label))

    # Run turn collecting steps, then replay for caller — simpler than true streaming of LLM tokens.
    # We emit steps after the fact with active/done; callers that need live steps use on_step via thread.
    response_holder: dict[str, Any] = {}

    def run() -> None:
        response_holder["r"] = run_ordering_turn(db, on_step=on_step, **kwargs)

    run()
    seen: list[str] = []
    for step_id, label in steps:
        if seen:
            yield ("step", {"id": seen[-1], "label": _label_for(seen[-1]), "status": "done"})
        seen.append(step_id)
        yield ("step", {"id": step_id, "label": label, "status": "active"})
    if seen:
        yield ("step", {"id": seen[-1], "label": _label_for(seen[-1]), "status": "done"})
    yield ("final", response_holder["r"])


def _label_for(step_id: str) -> str:
    return {
        "thinking": "Understanding what you need",
        "tool": "Updating your order",
        "reply": "Composing reply",
    }.get(step_id, step_id.replace("_", " ").title())


def _safe_tool_error(exc: Exception) -> str:
    return f'{{"ok": false, "error": "{type(exc).__name__}: {exc}"}}'


def _fallback_reply(ctx: OrderingContext, reply_language: str) -> str:
    lang = normalize_reply_language(reply_language)
    if ctx.last_order_id:
        if lang == "en":
            return f"Your order {ctx.last_order_id} is confirmed."
        return f"آپ کا آرڈر {ctx.last_order_id} کنفرم ہو گیا ہے۔"
    if ctx.cart.get("items"):
        total = ctx.cart.get("total", 0)
        if lang == "en":
            return f"Your cart total is Rs {total:,}. Shall I confirm the order?"
        return f"آپ کے کارٹ کا کل بل {total:,} روپے ہے۔ کیا میں آرڈر کنفرم کر دوں؟"
    if lang == "en":
        return "How can I help with your order?"
    return "آج آپ کیا آرڈر کرنا پسند کریں گے؟"


def confirm_session_order(
    db: Session,
    *,
    session_id: str,
    channel: str = "web",
    scheduled_for: str | None = None,
    order_type: str | None = None,
) -> dict[str, Any]:
    """Button path: place order from stored session cart (same service as confirm_order tool)."""
    from app.services.confirm_order import place_order_from_cart

    blob = load_ordering_session(db, session_id)
    cart = blob.get("cart") or dict(EMPTY_CART)
    editing_id = blob.get("editing_order_id")
    if editing_id:
        from app.services.order_edit import update_order_from_cart

        result = update_order_from_cart(
            db,
            order_id=editing_id,
            cart=cart,
            channel=channel,
        )
        if not result.get("ok"):
            return {
                "order_id": None,
                "status": "rejected",
                "eta_minutes": blob.get("eta_minutes"),
                "can_cancel": False,
                "can_change": False,
                "scheduled_for": scheduled_for,
                "evaluation": {"passed": False, "mismatches": [result.get("error") or "confirm_failed"]},
            }
        blob["cart"] = dict(EMPTY_CART)
        blob["needs_confirmation"] = False
        blob["editing_order_id"] = None
        blob["order_id"] = editing_id
        blob["order_status"] = result["order_status"]
        blob["last_order_id"] = editing_id
        blob["eta_minutes"] = result.get("eta_minutes")
        save_ordering_session(db, session_id, blob)
        return {
            "order_id": editing_id,
            "status": result["order_status"],
            "eta_minutes": result.get("eta_minutes"),
            "can_cancel": True,
            "can_change": True,
            "scheduled_for": scheduled_for,
            "evaluation": {"passed": True, "mismatches": []},
        }
    if not cart.get("items"):
        return {
            "order_id": None,
            "status": "rejected",
            "eta_minutes": None,
            "can_cancel": False,
            "can_change": False,
            "scheduled_for": None,
            "evaluation": {"passed": False, "mismatches": ["empty_cart"]},
        }
    result = place_order_from_cart(
        db,
        cart=cart,
        channel=channel,
        customer=blob.get("customer"),
        scheduled_for=scheduled_for,
        order_type=order_type or ("pickup" if scheduled_for else "takeaway"),
    )
    if not result.get("ok"):
        return {
            "order_id": None,
            "status": "rejected",
            "eta_minutes": blob.get("eta_minutes"),
            "can_cancel": False,
            "can_change": False,
            "scheduled_for": scheduled_for,
            "evaluation": {"passed": False, "mismatches": [result.get("error") or "confirm_failed"]},
        }
    blob["cart"] = dict(EMPTY_CART)
    blob["needs_confirmation"] = False
    blob["order_id"] = result["order_id"]
    blob["order_status"] = result["order_status"]
    blob["last_order_id"] = result["order_id"]
    blob["eta_minutes"] = result.get("eta_minutes")
    save_ordering_session(db, session_id, blob)
    return {
        "order_id": result["order_id"],
        "status": result["order_status"],
        "eta_minutes": result.get("eta_minutes"),
        "can_cancel": True,
        "can_change": True,
        "scheduled_for": scheduled_for,
        "evaluation": {"passed": True, "mismatches": []},
    }
