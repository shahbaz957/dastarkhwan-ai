"""Tool-calling ordering agent (Phase 1): menu → cart → confirm."""

from __future__ import annotations

import os
import json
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
        "Call confirm_order when the customer clearly confirms (exact phrase OR natural speech like "
        "ہاں آرڈر کنفرم کر دو / I confirm this order) and the cart is non-empty.\n"
        "For quantity SET commands use update_item, never add_item. For unclear speech ask the customer to clarify, never invent an item.\n"
        "After confirm_order succeeds, tell them the order_id (unchanged on edits), total, and ETA.\n"
        "For long menu lists use Markdown: section headings (**Mains**), bullet lines (- item — Rs price), blank lines between sections.\n"
        "For cancellation, call cancel_order when the customer says cancel it, yes, or similar — not only an exact phrase. "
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

    # Keep explicit multilingual cart operations out of the probabilistic router.
    from app.agent.cancel_routing import (
        assistant_awaiting_cancel_confirm,
        should_cancel_placed_order,
        wants_clear_pending_cart,
    )
    from app.agent.routing_helpers import is_affirmative_confirmation
    from app.agent.evaluator import parse_quantity_edit, resolve_quantity_edit
    from app.agent.cancel_phrases import is_cancel_question as _is_cancel_question
    from app.models import MenuItemModel
    import re

    lang = normalize_reply_language(reply_language or "en")
    urdu = lang == "ur"
    cancel_question = _is_cancel_question(message)
    edit = parse_quantity_edit(message)
    has_cart = bool(ctx.cart.get("items"))
    has_placed_order = bool(
        blob.get("last_order_id") or blob.get("order_id") or ctx.last_order_id
    )
    history_preview = list(blob.get("messages") or [])
    last_assistant = next(
        (t.get("content") for t in reversed(history_preview) if t.get("role") == "assistant"),
        None,
    )
    execute_order_cancel = should_cancel_placed_order(
        message,
        last_assistant=last_assistant,
        has_cart=has_cart,
        has_placed_order=has_placed_order,
    )
    forced_reply = None
    if cancel_question:
        forced_reply = "کیا آپ آرڈر منسوخ کرنا چاہتے ہیں؟" if urdu else "Do you want to cancel your order? Say 'cancel it' or 'yes' to confirm."
    elif wants_clear_pending_cart(message, has_cart):
        ctx.cart = dict(EMPTY_CART)
        ctx.state.update({"needs_confirmation": False, "editing_order_id": None, "scheduled_for": None, "eta_minutes": None, "recovery_verification_pending": False, "recovered_session": False})
        forced_reply = "آپ کا موجودہ کارٹ خالی کر دیا گیا ہے۔ کوئی نیا آرڈر نہیں دیا گیا۔" if urdu else "Your pending cart has been cancelled. No new order was placed."
    elif execute_order_cancel:
        match = re.search(r"\bord_[a-zA-Z0-9]+\b", message)
        result = json.loads(tools_by_name["cancel_order"].invoke({"order_id": match.group(0) if match else None}))
        if result.get("ok"):
            oid = result.get("order_id") or ctx.last_order_id
            forced_reply = f"آرڈر {oid} منسوخ ہو گیا ہے۔" if urdu else f"Order {oid} is cancelled."
        else:
            forced_reply = str(result.get("error") or "I could not cancel that order.")
    elif (
        has_cart
        and is_affirmative_confirmation(message)
        and not (
            assistant_awaiting_cancel_confirm(last_assistant)
            or should_cancel_placed_order(
                message,
                last_assistant=last_assistant,
                has_cart=has_cart,
                has_placed_order=has_placed_order,
            )
        )
    ):
        result = json.loads(tools_by_name["confirm_order"].invoke({"confirm": True}))
        if result.get("ok"):
            oid, total, eta = result["order_id"], result.get("total", 0), result.get("eta_minutes") or 25
            forced_reply = (f"آپ کا آرڈر کنفرم ہو گیا ہے! آرڈر نمبر {oid}، کل بل {total:,} روپے، تقریباً {eta} منٹ۔" if urdu else f"Your order is confirmed! Order ID {oid}. Total Rs {total:,}. Ready in about {eta} minutes.")
        else:
            forced_reply = str(result.get("error") or "I could not confirm the order. Your cart has not changed.")
    elif edit is not None and has_cart:
        target = resolve_quantity_edit(edit, db.query(MenuItemModel).all())
        if not target or not 1 <= target[1] <= 20 or sum(line.get("item_id") == target[0] for line in ctx.cart.get("items", [])) != 1:
            forced_reply = "Please specify one existing item and a quantity from 1 to 20."
        else:
            result = json.loads(tools_by_name["update_item"].invoke({"item": target[0], "qty": target[1]}))
            if result.get("ok"):
                total = ctx.cart.get("total", 0)
                forced_reply = f"مقدار {target[1]} کر دی گئی ہے۔ کل بل {total:,} روپے ہے۔ کیا میں آرڈر کنفرم کر دوں؟" if urdu else f"Updated quantity to {target[1]}. Total is Rs {total:,}. Shall I confirm?"
            else:
                forced_reply = "I could not update that quantity. Your cart has not changed."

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

    if forced_reply is not None:
        reply_text = forced_reply
    else:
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
                if name == "confirm_order" and (not has_cart or not is_affirmative_confirmation(message)):
                    result = '{"ok": false, "error": "Ask for explicit confirmation before placing an order"}'
                elif name == "cancel_order" and not should_cancel_placed_order(
                    message,
                    last_assistant=last_assistant,
                    has_cart=has_cart,
                    has_placed_order=has_placed_order,
                ):
                    result = '{"ok": false, "error": "Ask for explicit cancellation or clear the pending cart first"}'
                elif tool is None:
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
    if ctx.last_order_id and not ctx.cart.get("items"):
        status = ctx.last_order_status or "unknown"
        if lang == "en":
            return f"Your last order {ctx.last_order_id} has status {status}."
        return f"آپ کے پچھلے آرڈر {ctx.last_order_id} کی حالت {status} ہے۔"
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
            session_id=session_id,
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
        session_id=session_id,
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
