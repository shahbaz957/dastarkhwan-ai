from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import re
import unicodedata
from typing import Any, Callable, Iterator
from uuid import uuid4

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session, sessionmaker

from app.agent.clarify import clarify_node
from app.agent.confirm import confirm_node, is_explicit_confirmation
from app.agent.handoff import handoff_node
from app.agent.routing_helpers import (
    is_affirmative_confirmation,
    is_correction_during_confirmation,
    wants_confirm_route,
)
from app.agent.evaluator import evaluate_order, parse_quantity_edit, resolve_quantity_edit
from app.agent.order_node import order_node, quantity_before
from app.agent.router import router_node
from app.agent.state import (
    DastarkhwanAgentState,
    canonicalize_update,
    cart_as_payload,
    state_for_node,
)
from app.agent.substitution import substitute_item
from app.agent.verifier import verifier_node
from app.db import DATABASE_URL, SessionLocal
from app.models import MenuItemModel, OrderItemModel, OrderModel
from app.models import ReservationModel
from app.tools.booking import book_table
from app.tools.orders import cancel_order, get_order_status
from app.tools.validators import mask_phone, validate_phone
from app.routers.analytics import AnalyticsQuestion, query_analytics
from app.ops.inventory import deduct_order_inventory
from app.tools.cart import add_to_cart, update_cart
from app.tools.eta import estimate_eta
from app.tools.totals import calculate_total


# Tracks sessions already seen by this server process. PostgreSQL checkpoints
# survive restarts; this set lets the first request after a restart trigger recovery.
_active_sessions: set[str] = set()


@contextmanager
def postgres_checkpointer() -> Iterator[PostgresSaver]:
    """Open and initialize the PostgreSQL checkpoint store for the graph lifetime."""
    with PostgresSaver.from_conn_string(DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")) as checkpointer:
        checkpointer.setup()
        yield checkpointer


def graph_config(session_id: str) -> dict[str, dict[str, str]]:
    """Use the conversation session ID as LangGraph's persistent thread key."""
    if not session_id:
        raise ValueError("session_id is required for checkpointed agent conversations")
    return {
        "configurable": {"thread_id": session_id},
        "metadata": {"thread_id": session_id},
    }


def _clear_stuck_handoff_interrupt(graph: Any, config: dict) -> None:
    """If a prior evaluate→handoff left the thread paused, release it so the customer can continue."""
    from langgraph.types import Command

    try:
        snapshot = graph.get_state(config)
    except Exception:
        return
    tasks = getattr(snapshot, "tasks", None) or ()
    has_interrupt = False
    for task in tasks:
        interrupts = getattr(task, "interrupts", None) or ()
        if interrupts:
            has_interrupt = True
            break
    if not has_interrupt and not getattr(snapshot, "next", None):
        return
    if not has_interrupt:
        return
    try:
        values = snapshot.values or {}
        cart = cart_as_payload(values)
        # Keep cart + confirmation pending so "yes, confirm" still reaches save.
        graph.invoke(
            Command(
                resume={
                    "action": "modify",
                    "cart": cart,
                    "reply_text": "Continuing with your order.",
                }
            ),
            config=config,
        )
    except Exception:
        # Best-effort; a fresh turn may still succeed after a soft failure.
        return


def build_graph_input(graph: Any, state: DastarkhwanAgentState) -> tuple[dict[str, Any], dict[str, dict[str, str]]]:
    """Shared input preparation for invoke and stream (session recovery, thread id)."""
    session_id = state.get("session_id", "")
    config = graph_config(session_id)
    snapshot = graph.get_state(config)
    prior_values = snapshot.values or {}
    prior_cart = prior_values.get("cart") or []
    has_cart_items = bool(
        prior_cart.get("items") if isinstance(prior_cart, dict) else prior_cart
    )
    recoverable = bool(
        prior_values.get("session_id") == session_id
        and not prior_values.get("order_id")
        and has_cart_items
    )
    reconnect_event = recoverable and session_id not in _active_sessions
    input_state = {**state, "reconnect_event": reconnect_event}
    return input_state, config


def stream_graph_nodes(
    graph: Any,
    state: DastarkhwanAgentState,
) -> Iterator[tuple[str, Any]]:
    """Yield ``("node", node_name)`` then ``("final", state_values)``."""
    input_state, config = build_graph_input(graph, state)
    session_id = state.get("session_id", "")
    for chunk in graph.stream(input_state, config=config, stream_mode="updates"):
        for node_name in chunk:
            yield ("node", node_name)
    final = graph.get_state(config).values or {}
    _active_sessions.add(session_id)
    yield ("final", final)


def invoke_graph(
    graph: Any,
    state: DastarkhwanAgentState,
    *,
    resume: Any = None,
) -> dict:
    """Invoke or resume a conversation using its session_id as the checkpoint key."""
    from langgraph.types import Command

    session_id = state.get("session_id", "")
    config = graph_config(session_id)
    if resume is not None:
        result = graph.invoke(Command(resume=resume), config=config)
        _active_sessions.add(session_id)
        return result

    input_state, config = build_graph_input(graph, state)
    result = graph.invoke(input_state, config=config)
    _active_sessions.add(session_id)
    return result


def _using_db(
    db_session_factory: sessionmaker,
    node: Callable[[DastarkhwanAgentState, Session], dict],
) -> Callable[[DastarkhwanAgentState], dict]:
    def run(state: DastarkhwanAgentState) -> dict:
        db = db_session_factory()
        try:
            return canonicalize_update(node(state_for_node(state), db))
        finally:
            db.close()

    return run


def _adapt_node(node: Callable[[DastarkhwanAgentState], dict]) -> Callable[[DastarkhwanAgentState], dict]:
    def run(state: DastarkhwanAgentState) -> dict:
        return canonicalize_update(node(state_for_node(state)))

    return run


def _capture_user_turn(state: DastarkhwanAgentState) -> dict:
    transcript = list(state.get("messages", state.get("transcript", [])))
    user_message = state.get("reply_text", "")
    if user_message:
        transcript.append({"role": "user", "content": user_message})
    update = {
        "messages": transcript,
        "customer": state.get("customer") or {"name": None, "phone": None},
        "allergies": state.get("allergies", []),
        "clarification_count": state.get("clarification_count", 0),
        "status_action": None,
        "handoff_reason": state.get("handoff_reason"),
        "verification": state.get("verification") or {"passed": False, "mismatches": []},
    }
    phone_match = re.search(r"(?:\+?92)?0?3\d{2}[- ]?\d{7}", user_message)
    if phone_match and validate_phone(phone_match.group(0)):
        customer = dict(update["customer"])
        customer["phone"] = phone_match.group(0)
        update["customer"] = customer
    name_match = re.search(r"(?:my name is|mera naam)\s+([A-Za-z][A-Za-z '-]{0,59})", user_message, re.IGNORECASE)
    if name_match:
        customer = dict(update["customer"])
        customer["name"] = name_match.group(1).strip(" '-")
        update["customer"] = customer
    current_cart = cart_as_payload(state)
    update["cart"] = list(current_cart.get("items", []))
    update["cart_totals"] = {
        key: int(current_cart.get(key, 0) or 0)
        for key in ("subtotal", "tax", "total")
    }
    if state.get("order_id"):
        update["last_order_id"] = state.get("order_id")
        update.update(
            {
                "cart": [],
                "cart_totals": {"subtotal": 0, "tax": 0, "total": 0},
                "needs_confirmation": False,
                "order_id": None,
                "order_history_start": max(0, len(transcript) - 1),
                "clarification_count": 0,
                "order_status": None,
                "eta_minutes": None,
                "verification": {"passed": True, "mismatches": []},
            }
        )
    return update


def _route_after_capture(state: DastarkhwanAgentState) -> str:
    message = state.get("reply_text", "")
    if _is_cancel_cart(message) or _is_cancel_question(message) or _is_cancel_by_id(message):
        return "router"
    # Prefer finishing an in-progress recovery over re-showing "I recovered your cart"
    # (uvicorn reload clears _active_sessions and would otherwise loop forever).
    if state.get("recovery_verification_pending"):
        return "recovery_verify"
    if state.get("reconnect_event"):
        msg = state.get("reply_text") or ""
        if is_affirmative_confirmation(msg):
            # User already answering (e.g. "yes, confirm") — treat as verify, not a new recover nag.
            return "recovery_verify"
        return "recover"
    return "router"


def _format_readback(cart: dict) -> str:
    lines = []
    for item in cart.get("items", []):
        label = f"{item.get('qty', 1)} {item.get('name', item.get('item_id', 'item'))}"
        spice = (item.get("modifiers") or {}).get("spice_level")
        if spice:
            label += f" ({spice})"
        lines.append(label)
    return ", ".join(lines) if lines else "Your cart is empty"


def _prefers_urdu(state: DastarkhwanAgentState) -> bool:
    from app.agent.lang_prefs import wants_urdu_reply

    # Honor UI "Agent replies" (reply_language). Do NOT force Urdu just because channel=voice.
    return wants_urdu_reply(dict(state))


def _recover_session_node(state: DastarkhwanAgentState) -> dict:
    cart = cart_as_payload(state)
    if not cart.get("items"):
        return {
            "reconnect_event": False,
            "recovered_session": False,
            "recovery_verification_pending": False,
        }
    urdu_mode = _prefers_urdu(state)
    # Hardcoded recover copy only when the customer has NOT already confirmed.
    reply_text = (
        f"آپ کا پچھلا کارٹ بحال کر دیا گیا ہے: {_format_readback(cart)}۔ کل بل {cart.get('total', 0):,} روپے ہے۔ "
        "براہ کرم تصدیق کریں کہ یہ درست ہے یا بتائیں کہ کیا تبدیل کرنا ہے۔"
        if urdu_mode
        else (
            f"I recovered your cart: {_format_readback(cart)}. The total is "
            f"Rs {cart.get('total', 0):,}. Please verify that this cart is correct "
            "or tell me what to change. I won't submit it until you verify it."
        )
    )
    return {
        "reconnect_event": False,
        "recovered_session": True,
        "recovery_verification_pending": True,
        "needs_confirmation": False,
        "handoff": False,
        "handoff_reason": None,
        "reply_text": reply_text,
    }


def _verify_recovered_cart_node(state: DastarkhwanAgentState) -> dict:
    cart = cart_as_payload(state)
    if not cart.get("items"):
        return {
            "reconnect_event": False,
            "recovery_verification_pending": False,
            "recovered_session": False,
            "needs_confirmation": False,
            "interrupted": True,
        }
    message = state.get("reply_text", "").strip().lower()
    urdu_mode = _prefers_urdu(state)
    if is_correction_during_confirmation(message):
        return {
            "reconnect_event": False,
            "recovery_verification_pending": False,
            "recovered_session": False,
            "needs_confirmation": True,
            "interrupted": True,
        }

    # "yes" / "yes, please confirm the order" — use shared affirmative helper (not exact-match only).
    if is_affirmative_confirmation(message):
        passed = {"passed": True, "mismatches": []}
        # If they already asked to confirm, place now — don't ask "shall I confirm?" again.
        if "confirm" in message or "کنفرم" in message or "پکا" in message:
            return {
                "reconnect_event": False,
                "recovery_verification_pending": False,
                "recovered_session": False,
                "needs_confirmation": False,
                "order_status": "placed",
                "verification": passed,
                "evaluation": passed,
                "handoff": False,
                "handoff_reason": None,
                "reply_text": (
                    "آرڈر محفوظ کیا جا رہا ہے…"
                    if urdu_mode
                    else "Placing your order now…"
                ),
            }
        reply_text = (
            f"شکریہ، آپ کا کارٹ تصدیق شدہ ہے: {_format_readback(cart)}۔ کل بل {cart.get('total', 0):,} روپے ہے۔ کیا میں آرڈر کنفرم کر دوں؟"
            if urdu_mode
            else (
                f"Thanks, I have the verified cart: {_format_readback(cart)}. "
                f"Total is Rs {cart.get('total', 0):,}. Shall I confirm this order?"
            )
        )
        return {
            "reconnect_event": False,
            "recovery_verification_pending": False,
            "recovered_session": False,
            "needs_confirmation": True,
            "verification": passed,
            "evaluation": passed,
            "handoff": False,
            "handoff_reason": None,
            "reply_text": reply_text,
        }

    reply_text = (
        f"براہ کرم بحال شدہ کارٹ کی تصدیق کریں: {_format_readback(cart)}۔ کل بل {cart.get('total', 0):,} روپے ہے۔ "
        "اگر درست ہے تو ہاں کہیں یا تبدیلی بتائیں۔"
        if urdu_mode
        else (
            f"Please verify the recovered cart: {_format_readback(cart)}. "
            f"Total is Rs {cart.get('total', 0):,}. Say yes if it is correct, "
            "or tell me what to change."
        )
    )
    return {
        "reconnect_event": False,
        "recovered_session": True,
        "recovery_verification_pending": True,
        "needs_confirmation": False,
        "reply_text": reply_text,
    }


def _route_after_recovery_verification(state: DastarkhwanAgentState) -> str:
    if state.get("order_status") == "placed" and cart_as_payload(state).get("items"):
        return "save"
    if not cart_as_payload(state).get("items"):
        return "router"
    return "barge_in" if state.get("interrupted") else "finish"


def _append_assistant_turn(state: DastarkhwanAgentState) -> dict:
    transcript = list(state.get("messages", []))
    reply_text = state.get("reply_text", "")
    if reply_text:
        transcript.append({"role": "assistant", "content": reply_text})
    return {"messages": transcript}


def _tools_node(state: DastarkhwanAgentState, db: Session) -> dict:
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    return {"cart": calculate_total(cart, db), "interrupted": False}


def _verifier_node(state: DastarkhwanAgentState, db: Session) -> dict:
    result = verifier_node(state, db)
    evaluation = result.get("evaluation", {})
    return {
        **result,
        **({"clarification_count": 0} if evaluation.get("passed") else {}),
        "evaluation": {
            "passed": evaluation.get("passed", False),
            "mismatches": evaluation.get("mismatches", []),
        },
    }


def _substitution_node(state: DastarkhwanAgentState, db: Session) -> dict:
    sold_out_item_id = state.get("sold_out_item_id")
    if not sold_out_item_id:
        return {"substitution_options": []}

    options = substitute_item(
        sold_out_item_id,
        db,
        allergies=state.get("allergies", []),
    )
    if options:
        urdu_mode = _prefers_urdu(state)
        options_text = "; ".join(
            f"{option['name']} (Rs {option['price']:,})" for option in options
        )
        if state.get("substitution_reason") == "allergy":
            reply_text = (
                f"{state.get('pending_item', 'یہ ڈش')} میں الرجی والا جزو موجود ہو سکتا ہے۔ "
                f"یہ محفوظ متبادل دستیاب ہیں: {options_text}۔ ان میں سے کون سا شامل کروں؟"
                if urdu_mode
                else (
                    f"{state.get('pending_item', 'That item')} may contain an allergen you mentioned. "
                    f"These allergy-safe options are available: {options_text}. Which should I add?"
                )
            )
        else:
            reply_text = (
                f"معذرت، یہ ڈش اس وقت دستیاب نہیں ہے۔ آپ ان میں سے منتخب کر سکتے ہیں: "
                f"{options_text}۔ کس آپشن کو شامل کروں؟"
                if urdu_mode
                else (
                    f"Yeh item available nahi hai. Aap in mein se chun sakte hain: "
                    f"{options_text}. Kis option ko add karoon?"
                )
            )
    else:
        urdu_mode = _prefers_urdu(state)
        if state.get("substitution_reason") == "allergy":
            reply_text = (
                "معذرت، کوئی الرجی سے محفوظ متبادل نہیں ملا۔ براہ کرم کوئی اور ڈش منتخب کریں۔"
                if urdu_mode
                else "I couldn't find an allergy-safe substitute. Please choose another menu item."
            )
        else:
            reply_text = (
                "معذرت، یہ ڈش دستیاب نہیں ہے اور اس وقت کوئی متبادل بھی موجود نہیں۔"
                if urdu_mode
                else "Yeh item available nahi hai aur abhi koi munasib alternative nahi mila."
            )
    return {"substitution_options": options, "reply_text": reply_text,
            "needs_confirmation": False, "sold_out_item_id": None, "substitution_reason": None}


def _barge_in_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """Apply a correction to the pending cart, then prepare a new readback."""
    message = state.get("reply_text", "")
    lowered = message.lower()
    if re.search(r"\bperson\s*\d+\b", lowered) and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", lowered):
        return order_node({**state, "needs_confirmation": False, "interrupted": False}, db)
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    menu_rows = db.query(MenuItemModel).all()
    menu_items = {
        row.id: {
            "id": row.id,
            "name": row.name,
            "price": row.price,
            "category": row.category,
            "type": row.type,
            "modifiers": row.modifiers or [],
            "slots": row.slots or [],
            "allergens": row.allergens or [],
            "aliases": row.aliases or [],
            "prep_time_minutes": row.prep_time_minutes,
        }
        for row in menu_rows
    }

    # A quantity SET is different from adding more items. Handle it before the
    # legacy barge-in parser, independent of the LLM's intent classification.
    edit = parse_quantity_edit(message)
    if edit is not None:
        resolved = resolve_quantity_edit(edit, menu_rows)
        def unchanged(reply: str) -> dict:
            return {"cart": cart, "needs_confirmation": bool(cart.get("items")),
                    "interrupted": False, "reply_text": reply}
        if resolved is None:
            return unchanged("Which existing menu item would you like to change?")
        item_id, qty = resolved
        indices = [i for i, line in enumerate(cart.get("items", []))
                   if line.get("item_id") == item_id]
        if len(indices) != 1:
            return unchanged("Please specify one existing cart item to change.")
        if not 1 <= qty <= 20:
            return unchanged("Please choose a quantity from 1 to 20, or ask staff for a larger order.")
        row = next(r for r in menu_rows if r.id == item_id)
        if not row.available:
            return unchanged(f"{row.name} is currently unavailable. Your cart has not changed.")
        updated = update_cart(cart, item_index=indices[0], qty=qty,
                              menu_items_dict=menu_items,
                              allergies=state.get("allergies", []))
        if not updated.get("evaluation", {}).get("passed", False):
            return unchanged("That quantity could not be applied because of an order limit or cart validation. Your cart has not changed.")
        updated = calculate_total(updated, db)
        eta = estimate_eta(updated.get("items", []), db)
        return {"cart": updated, "needs_confirmation": True, "interrupted": False,
                "eta_minutes": eta, "clarification_count": 0,
                "reply_text": f"Updated order: {_format_readback(updated)}. Total is Rs {updated['total']:,} including tax, about {eta} minutes. Shall I confirm this order?"}

    if _prefers_order_over_barge_in(state):
        return order_node({**state, "interrupted": False}, db)

    # Apply a quantity correction to an existing line before processing any
    # additional item in the same utterance.
    if re.search(r"\b(nahi|nahin|wait|actually|instead)\b", lowered) and cart.get("items"):
        qty_match = re.search(r"\b(\d+)\s*(?:kar|kardo|kar dein|kar do)\b", lowered)
        if not qty_match and re.search(r"\b(ek|aik|one)\s+(?:spicy|mild|medium)?\s*kar\b", lowered):
            qty = 1
        else:
            qty = int(qty_match.group(1)) if qty_match else None
        if qty is not None:
            target_index = None
            mentioned_existing = [i for i, line in enumerate(cart.get("items", []))
                                  if any(term and term.lower() in lowered for term in
                                         [line.get("name", ""), line.get("item_id", ""),
                                          *(next((r.aliases or [] for r in menu_rows if r.id == line.get("item_id")), []))])]
            if len(mentioned_existing) == 1:
                target_index = mentioned_existing[0]
            elif len(cart.get("items", [])) == 1:
                target_index = 0
            if target_index is not None:
                line = cart["items"][target_index]
                modifiers = dict(line.get("modifiers") or {})
                if "spicy" in lowered:
                    modifiers["spice_level"] = "spicy"
                elif "mild" in lowered:
                    modifiers["spice_level"] = "mild"
                cart = update_cart(cart, item_index=target_index, qty=qty, modifiers=modifiers,
                                   menu_items_dict=menu_items, allergies=state.get("allergies", []))
                additional = re.search(r"\b(?:aur|also|bhi)\s+(.+)$", message, re.IGNORECASE)
                if additional:
                    return order_node({**state, "reply_text": additional.group(1), "cart": cart,
                                       "needs_confirmation": False, "interrupted": False}, db)
                cart = calculate_total(cart, db)
                eta = estimate_eta(cart.get("items", []), db)
                return {"cart": cart, "needs_confirmation": True, "interrupted": False, "eta_minutes": eta,
                        "reply_text": f"Updated order quantity. Total is Rs {cart.get('total', 0):,} including tax, about {eta} minutes. Shall I confirm?"}

    mentioned = []
    for row in menu_rows:
        terms = [row.name, row.id, *(row.aliases or [])]
        best_term = max(
            (term for term in terms if term and term.lower() in lowered),
            key=len,
            default=None,
        )
        if best_term:
            mentioned.append((len(best_term), row))
    matched_item = max(mentioned, key=lambda match: match[0])[1] if mentioned else None

    # A clearly additive utterance can use the ordinary order parser, preserving
    # the confirmed cart contents and adding the requested line.
    if matched_item and re.search(r"\b(add|also|aur|bhi|saath)\b", lowered):
        return order_node(
            {**state, "needs_confirmation": False, "interrupted": False},
            db,
        )

    items = cart.get("items", [])
    target_index = None
    if matched_item:
        target_index = next(
            (i for i, line in enumerate(items) if line.get("item_id") == matched_item.id),
            None,
        )
    if target_index is None:
        mentioned_lines = []
        for index, line in enumerate(items):
            menu_row = next((row for row in menu_rows if row.id == line.get("item_id")), None)
            terms = [line.get("name", ""), line.get("item_id", "")]
            if menu_row:
                terms.extend(menu_row.aliases or [])
            if any(term and term.lower() in lowered for term in terms):
                mentioned_lines.append(index)
        if len(mentioned_lines) == 1:
            target_index = mentioned_lines[0]
        elif len(items) == 1 and not matched_item:
            target_index = 0

    qty_match = re.search(r"\b(\d+)\b", lowered)
    if qty_match:
        new_qty = int(qty_match.group(1))
    elif re.search(r"\b(ek|aik|one)\b", lowered) or "ایک" in lowered:
        new_qty = 1
    elif re.search(r"\b(two)\b", lowered) or "دو" in lowered:
        new_qty = 2
    elif "تین" in lowered:
        new_qty = 3
    elif "چار" in lowered:
        new_qty = 4
    else:
        new_qty = quantity_before(lowered, default=None)

    spice_level = None
    if "spicy" in lowered or "tez mirch" in lowered or "تیز مرچ" in lowered:
        spice_level = "spicy"
    elif "mild" in lowered or "kam mirch" in lowered or "not spicy" in lowered or "کم مرچ" in lowered or "ہلکی مرچ" in lowered:
        spice_level = "mild"
    elif "medium" in lowered or "درمیانی" in lowered:
        spice_level = "medium"

    remove_item = bool(re.search(r"\b(remove|hata|nikaal|cancel)\b", lowered) or any(w in lowered for w in ("ہٹا", "نکال", "ختم")))
    correction_words = ("wait", "actually", "instead", "nahi", "nahin", "no", "change", "replace", "نہیں", "بدل", "رکو", "بجائے")
    is_replacement = any(word in lowered for word in correction_words)

    if target_index is not None and matched_item and matched_item.id != items[target_index].get("item_id") and is_replacement:
        old_line = items[target_index]
        replacement_qty = new_qty if new_qty is not None else old_line.get("qty", 1)
        cart = update_cart(cart, item_index=target_index, remove=True)
        cart = add_to_cart(
            cart,
            item_id=matched_item.id,
            name=matched_item.name,
            unit_price=matched_item.price,
            qty=replacement_qty,
            modifiers={"spice_level": spice_level} if spice_level else {},
            selections={},
            person_label=old_line.get("person_label"),
            menu_items_dict=menu_items,
            allergies=state.get("allergies", []),
        )
    elif target_index is not None and (new_qty is not None or spice_level or remove_item):
        line = items[target_index]
        modifiers = dict(line.get("modifiers") or {})
        if spice_level:
            modifiers["spice_level"] = spice_level
        cart = update_cart(
            cart,
            item_index=target_index,
            qty=new_qty,
            modifiers=modifiers if spice_level else None,
            remove=remove_item,
            menu_items_dict=menu_items,
            allergies=state.get("allergies", []),
        )
    else:
        return {
            "cart": cart,
            "needs_confirmation": False,
            "interrupted": False,
            "reply_text": "What would you like me to change in the order?",
        }

    cart = calculate_total(cart, db)
    if cart.get("items"):
        eta = estimate_eta(cart["items"], db)
        readback_items = []
        for line in cart["items"]:
            modifiers = line.get("modifiers") or {}
            spice = modifiers.get("spice_level")
            label = f"{line.get('qty', 1)} {line.get('name', line['item_id'])}"
            if spice:
                label += f" ({spice})"
            readback_items.append(label)
        reply_text = (
            f"Updated order: {', '.join(readback_items)}. Total is Rs "
            f"{cart.get('total', 0):,} including tax, about {eta} minutes. "
            "Shall I confirm this order?"
        )
        return {
            "cart": cart,
            "needs_confirmation": True,
            "interrupted": False,
            "reply_text": reply_text,
            "eta_minutes": eta,
        }

    return {
        "cart": cart,
        "needs_confirmation": False,
        "interrupted": False,
        "reply_text": "I removed that item. Would you like to add anything else?",
        "eta_minutes": None,
    }


def _save_order_node(
    state: DastarkhwanAgentState,
    db: Session,
) -> dict:
    evaluation = state.get("evaluation") or state.get("verification") or {}
    if evaluation.get("passed") is not True:
        raise ValueError("Refusing to save an order that has not passed verification")

    cart = cart_as_payload(state)
    items = cart.get("items", [])
    if not items:
        raise ValueError("Refusing to save an empty cart")
    validation = verifier_node({**state, "cart": cart}, db).get("evaluation", {})
    if not validation.get("passed"):
        raise ValueError("Refusing to save an invalid cart")

    order_id = f"ord_{uuid4().hex[:12]}"
    eta_minutes = state.get("eta_minutes") or 25
    created_at = datetime.now(timezone.utc).isoformat()
    status = "scheduled" if state.get("scheduled_for") else "placed"
    order = OrderModel(
        order_id=order_id,
        status=status,
        subtotal=cart.get("subtotal", 0),
        tax=cart.get("tax", 0),
        total=cart.get("total", 0),
        created_at=created_at,
        channel=state.get("channel", "web"),
        scheduled_for=state.get("scheduled_for"),
        start_preparing_at=state.get("start_preparing_at"),
        eta_minutes=eta_minutes,
        customer_name=(state.get("customer") or {}).get("name"),
        phone_masked=mask_phone((state.get("customer") or {}).get("phone")),
        order_type=state.get("order_type", "takeaway"),
        pickup_code=state.get("pickup_code"),
        evaluation={
            "passed": evaluation.get("passed", False),
            "mismatches": evaluation.get("mismatches", []),
        },
        status_history=[{"status": status, "timestamp": created_at}],
    )
    db.add(order)
    for item in items:
        db.add(
            OrderItemModel(
                order_id=order_id,
                item_id=item["item_id"],
                name=item.get("name", item["item_id"]),
                qty=item.get("qty", 1),
                modifiers=item.get("modifiers", {}),
                selections=item.get("selections", {}),
                person_label=item.get("person_label"),
                unit_price=item.get("unit_price", 0),
                line_total=item.get("line_total", 0),
            )
        )
    db.flush()
    deduct_order_inventory(order, db)
    db.commit()

    urdu_mode = _prefers_urdu(state)
    pickup = ""
    if state.get("scheduled_for"):
        when = datetime.fromisoformat(state["scheduled_for"])
        pickup = (
            f" پک اپ {when.strftime('%A, %B %d at %I:%M %p')}، کوڈ {state.get('pickup_code', 'pending')}۔"
            if urdu_mode
            else f" Pickup {when.strftime('%A, %B %d at %I:%M %p')}, code {state.get('pickup_code', 'pending')}."
        )
    reply = (
        f"آپ کا آرڈر کنفرم ہو گیا ہے! آرڈر نمبر {order_id}، کل بل {cart.get('total', 0):,} روپے، "
        f"تقریباً {eta_minutes} منٹ میں تیار۔{pickup}"
        if urdu_mode
        else (
            f"Your order is confirmed! Order ID {order_id}. "
            f"Total Rs {cart.get('total', 0):,}. Ready in about {eta_minutes} minutes.{pickup}"
        )
    )

    return {
        "order_id": order_id,
        "order_status": status,
        "needs_confirmation": False,
        "handoff": False,
        "handoff_reason": None,
        "cart": [],
        "cart_totals": {"subtotal": 0, "tax": 0, "total": 0},
        "reply_text": reply,
        "last_order_id": order_id,
    }


def _handoff_for_customer_request(state: DastarkhwanAgentState, db: Session) -> dict:
    if state.get("handoff_reason"):
        return handoff_node(state, db)
    return handoff_node({**state, "handoff_reason": "customer_request"}, db)


def _greeting_node(state: DastarkhwanAgentState) -> dict:
    urdu_mode = _prefers_urdu(state)
    return {
        "reply_text": (
            "السلام علیکم! دسترخوان اے آئی میں خوش آمدید۔ آج آپ کیا آرڈر کرنا پسند کریں گے؟"
            if urdu_mode
            else "Assalam-o-alaikum! Welcome to Dastarkhwan AI. What would you like to order today?"
        ),
        "needs_confirmation": False,
    }


def _unsupported_intent_node(state: DastarkhwanAgentState) -> dict:
    urdu_mode = _prefers_urdu(state)
    return {
        "reply_text": (
            "میں ابھی آپ کا آرڈر لینے میں مدد کر سکتا ہوں۔ آپ کیا آرڈر کرنا چاہیں گے؟"
            if urdu_mode
            else "I can help place an order right now. What would you like to order?"
        ),
        "needs_confirmation": False,
    }


def _booking_node(state: DastarkhwanAgentState, db: Session) -> dict:
    message = state.get("reply_text", "")
    customer = state.get("customer") or {}
    if not customer.get("name") or not validate_phone(customer.get("phone", "")):
        missing = "your name and Pakistani mobile number" if not customer.get("name") and not customer.get("phone") else (
            "your name" if not customer.get("name") else "a valid Pakistani mobile number"
        )
        return {"reply_text": f"Please share {missing} so I can make the reservation.", "needs_confirmation": False}
    party = re.search(r"\b(\d+)\s*(?:logo|log|people|persons|guests?)\b", message.lower())
    date_text = "tomorrow" if any(t in message.lower() for t in ("kal", "tomorrow")) else "today"
    time_match = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:baje|am|pm)?|raat\s+\d{1,2}\s+baje|shaam\s+\d{1,2}\s+baje)\b", message.lower())
    if not party or not time_match:
        return {"reply_text": "Table booking ke liye date, time aur guests ki tadaad bata dein.", "needs_confirmation": False}
    normalized = book_table(
        name=customer["name"],
        phone=customer["phone"],
        date=date_text, time=time_match.group(0), party_size=int(party.group(1)), db=db,
    )
    return {"reply_text": (f"Reservation read-back for {customer['name']}, phone {customer['phone']}: "
                           f"{normalized['readback']}"), "needs_confirmation": False,
            "reservation_id": normalized["reservation_id"]}


def _analytics_query_node(state: DastarkhwanAgentState, db: Session) -> dict:
    result = query_analytics(AnalyticsQuestion(question=state.get("reply_text", "")), db)
    return {"reply_text": result["answer"], "analytics_data": result["data"], "needs_confirmation": False}


def _menu_node(_: DastarkhwanAgentState, db: Session) -> dict:
    items = db.query(MenuItemModel).filter(MenuItemModel.available.is_(True)).order_by(MenuItemModel.category, MenuItemModel.name).all()
    if not items:
        return {"reply_text": "I don’t have any available menu items right now.", "needs_confirmation": False}
    listing = ", ".join(f"{item.name} (Rs {item.price:,})" for item in items)
    return {"reply_text": f"Available menu: {listing}", "needs_confirmation": False}


def _cart_node(state: DastarkhwanAgentState, db: Session) -> dict:
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    if cart.get("items"):
        return {
            "reply_text": (
                f"Your cart has {_format_readback(cart)}. The total is "
                f"Rs {cart.get('total', 0):,}."
                + (" Shall I confirm this order?" if state.get("needs_confirmation") else "")
            )
        }

    last_order_id = state.get("last_order_id")
    if last_order_id:
        order = db.query(OrderModel).filter(OrderModel.order_id == last_order_id).first()
        if order:
            lines = [
                f"{item.qty} {item.name}"
                + (f" ({(item.modifiers or {}).get('spice_level')})" if (item.modifiers or {}).get("spice_level") else "")
                for item in order.items
            ]
            items_text = ", ".join(lines) if lines else "no items"
            return {
                "order_id": order.order_id,
                "order_status": order.status,
                "needs_confirmation": False,
                "reply_text": (
                    f"Your current cart is empty. Your last order {order.order_id} "
                    f"contains {items_text}, total Rs {order.total:,}, status {order.status}."
                ),
            }
    return {"needs_confirmation": False, "reply_text": "Your cart is empty. What would you like to order?"}


def _status_node(state: DastarkhwanAgentState, db: Session) -> dict:
    message = state.get("reply_text", "")
    order_match = re.search(r"\bord_[a-zA-Z0-9]+\b", message)
    order_id = order_match.group(0) if order_match else state.get("last_order_id") or state.get("order_id")
    if _is_cancel_question(message):
        return {"reply_text": "Do you want to cancel the order? Say 'Cancel my order' to confirm cancellation.",
                "needs_confirmation": bool(state.get("needs_confirmation"))}
    if _is_cancel_cart(message) and _is_cart_only(message):
        return {"reply_text": "Your pending cart is already empty. No placed order was cancelled.", "needs_confirmation": False}
    explicit_cancel = _is_cancel_cart(message) or _is_cancel_by_id(message)
    if explicit_cancel:
        # A pending cart and a placed order are different. Never cancel a
        # placed order while an unrelated pending cart is being edited.
        cart = state.get("cart") or {}
        if cart.get("items") and not state.get("order_id"):
            return {"reply_text": "You have a pending cart. Use My Orders to cancel a previously placed order.",
                    "needs_confirmation": bool(state.get("needs_confirmation"))}
        if not order_id:
            return {"reply_text": "There is no pending cart. Please share the order ID of the placed order you want to cancel.", "needs_confirmation": False}
        result, status_code = cancel_order(order_id, db)
        if status_code == 200:
            return {"reply_text": f"Order {order_id} is cancelled.",
                    "cart": {"items": [], "subtotal": 0, "tax": 0, "total": 0},
                    "order_id": order_id, "last_order_id": order_id,
                    "order_status": "cancelled", "needs_confirmation": False,
                    "eta_minutes": None, "scheduled_for": None,
                    "start_preparing_at": None, "pickup_code": None,
                    "clarification_count": 0, "status_action": None}
        return {"reply_text": result.get("error", "I could not cancel that order."), "needs_confirmation": False}
    # A model classification alone must not authorize cancellation.
    if state.get("status_action") == "cancel":
        return {"reply_text": "Please explicitly say 'Cancel my order' if you want to cancel it.",
                "needs_confirmation": bool(state.get("needs_confirmation"))}
    if not order_id:
        return {"reply_text": "Please share your order ID so I can check or cancel it.", "needs_confirmation": False}
    result, status_code = get_order_status(order_id, db)
    if status_code != 200:
        return {"reply_text": result.get("error", "I could not find that order."), "needs_confirmation": False}
    return {"reply_text": f"Order {order_id} is {result['status']}." +
            (f" Estimated time: {result['eta_minutes']} minutes." if result.get("eta_minutes") else ""),
            "needs_confirmation": False}


def _prefers_order_over_barge_in(state: DastarkhwanAgentState) -> bool:
    """New items / drink questions during confirmation go to order_node, not regex-only barge_in."""
    plan_intent = (state.get("llm_plan") or {}).get("intent")
    if plan_intent in ("cart_action", "menu_question", "clarify"):
        return True
    msg = state.get("reply_text", "").lower()
    if re.search(r"بوتل|bottle|drink|مشروب|بھی|ایڈ|ڈال|add", msg):
        return True
    if re.search(r"\b(pepsi|coke|coca|7up|seven|sprite|fanta|پیپسی|کوک|سیون)\b", msg):
        return True
    if re.search(
        r"\b(person\s*\d+|change|actually|instead|remove|without|no\s+mayo|hata|nikaal|nahi|nahin|wait)\b",
        msg,
    ) or any(w in msg for w in ("بدل", "ہٹا", "نکال", "نہیں", "رکو", "بجائے", "کم مرچ", "تیز مرچ")):
        return False
    return False


def _normalize_cancel_message(message: str) -> str:
    text = unicodedata.normalize("NFKC", message).lower()
    text = "".join(ch for ch in text if not unicodedata.category(ch).startswith("M"))
    words = re.sub(r"[^\w\s]", " ", text).split()
    aliases = {
        "آرڈر": "order", "ارڈر": "order", "کینسل": "cancel",
        "کنسل": "cancel", "منسوخ": "cancel", "رد": "cancel",
        "کر": "kar", "دو": "do", "دیں": "dein", "کرو": "karo",
        "کریں": "karein", "میرا": "my", "پلیز": "please",
        "کارٹ": "cart", "خالی": "clear", "کرنا": "karna",
        "ہے": "hai", "دوں": "doon", "چاہتا": "chahta", "چاہتی": "chahti",
        "ہوں": "hoon", "جی": "ji", "ہاں": "haan",
    }
    normalized = " ".join(aliases.get(word, word) for word in words)
    return normalized.removeprefix("please ").removesuffix(" please")


def _is_cancel_question(message: str) -> bool:
    normalized = _normalize_cancel_message(message)
    return normalized in {
        "cancel kar doon", "cancel kar dun", "order cancel kar doon", "order cancel kar dun",
        "should i cancel", "should i cancel my order", "should i cancel the order",
        "can i cancel", "can i cancel my order", "can i cancel the order",
    } or ("?" in message and _is_cancel_cart(message))


def _is_cart_only(message: str) -> bool:
    return "cart" in _normalize_cancel_message(message).split()


def _is_cancel_by_id(message: str) -> bool:
    return bool(re.fullmatch(r"(?:cancel(?: order)? ord_[a-z0-9]+|ord_[a-z0-9]+ cancel(?: kar (?:do|dein))?)", _normalize_cancel_message(message))) and "?" not in message


def _is_cancel_cart(message: str) -> bool:
    # Exact phrases only: do not infer destructive actions from negations,
    # item-specific commands or table reservations.
    normalized = _normalize_cancel_message(message)
    return normalized in {
        "cancel", "cancel order", "cancel my order", "cancel the order",
        "cancel cart", "clear cart", "order cancel", "my order cancel",
        "cart cancel", "cart clear", "cancel kar do", "cancel kar dein",
        "cancel karo", "cancel karein", "order cancel kar do",
        "order cancel kar dein", "order cancel karo", "order cancel karein",
        "my order cancel kar do", "my order cancel kar dein",
        "mera order cancel kar do", "mera order cancel kar dein",
        "order radd kar do", "mera order radd kar do", "cart clear kar do",
        "cart cancel kar do", "cart clear kar dein", "cancel karna hai",
        "order cancel karna hai", "my order cancel karna hai",
        "mera order cancel karna hai", "cancel karna chahta hoon",
        "cancel karna chahti hoon", "i want to cancel", "i want to cancel my order",
        "haan cancel kar do", "ji cancel kar do", "yes cancel my order",
    }


def _cancel_cart_node(state: DastarkhwanAgentState) -> dict:
    return {"cart": {"items": [], "subtotal": 0, "tax": 0, "total": 0},
            "needs_confirmation": False, "order_status": None, "eta_minutes": None,
            "pending_item": None, "sold_out_item_id": None, "substitution_reason": None,
            "scheduled_for": None, "pickup_code": None, "start_preparing_at": None,
            "recovery_verification_pending": False, "recovered_session": False,
            "clarification_count": 0, "interrupted": False,
            "order_history_start": len(state.get("messages", [])),
            "reply_text": "Your pending cart has been cancelled. No order was placed."}


def _route_after_router(state: DastarkhwanAgentState) -> str:
    message = state.get("reply_text", "").lower()
    intent = state.get("intent")
    cart = state.get("cart") or []
    if _is_cancel_question(message):
        return "status"
    if _is_cancel_cart(message):
        if (cart.get("items") if isinstance(cart, dict) else cart) and not state.get("order_id"):
            return "cancel_cart"
        return "status"
    if _is_cancel_by_id(message):
        return "status"
    if state.get("recovery_verification_pending") and cart:
        return "recovery_verify"
    if cart_as_payload(state).get("items") and is_explicit_confirmation(message):
        return "confirm"
    if cart_as_payload(state).get("items") and parse_quantity_edit(message) is not None:
        return "barge_in"
    additive = re.search(r"\b(?:add|shamil)\b|ایڈ|شامل", message)
    other_request = re.search(r"\b(?:staff|human|manager|complaint|reserve|reservation|booking|book|table|cancel|remove|replace|instead|without|change|not|no|nahi|nahin|mat)\b|اسٹاف|عملہ|انسان|شکایت|میز|ٹیبل|کینسل|ہٹا|نکال|نہیں", message)
    if cart_as_payload(state).get("items") and additive and not other_request:
        return "order"
    if state.get("intent") == "menu_question":
        return "order"
    if state.get("interrupted") and state.get("needs_confirmation"):
        return "order" if _prefers_order_over_barge_in(state) else "barge_in"
    if state.get("interrupted"):
        return "order"
    if intent in ("cart", "complaint", "booking", "menu", "status", "analytics"):
        return {"complaint": "handoff"}.get(intent, intent)
    if intent == "advance_pickup":
        return "order"
    lowered_msg = state.get("reply_text", "").lower()
    if state.get("needs_confirmation") and (
        re.search(
            r"\b(person\s*\d+|change|actually|instead|remove|without|no\s+mayo|hata|nikaal|nahi|nahin|wait)\b",
            lowered_msg,
        )
        or any(w in lowered_msg for w in ("بدل", "ہٹا", "نکال", "نہیں", "رکو", "بجائے", "کم مرچ", "تیز مرچ"))
    ):
        return "order" if _prefers_order_over_barge_in(state) else "barge_in"
    if state.get("needs_confirmation"):
        if state.get("intent") in ("order", "menu_question"):
            return "order"
        if _prefers_order_over_barge_in(state):
            return "order"
        return "confirm"
    # Explicit confirm intent with a cart (e.g. after clearing a stuck handoff).
    if state.get("intent") == "confirm" and cart_as_payload(state).get("items"):
        return "confirm"
    if state.get("intent") == "greeting":
        return "greeting"
    if state.get("intent") == "complaint":
        return "handoff"
    if state.get("intent") == "booking":
        return "booking"
    if state.get("intent") == "menu":
        return "menu"
    if state.get("intent") == "status":
        return "status"
    if state.get("intent") == "analytics":
        return "analytics"
    if state.get("intent") in ("order", "advance_pickup"):
        return "order"
    return "unsupported"


def _route_after_tools(state: DastarkhwanAgentState) -> str:
    if state.get("handoff"):
        return "handoff"
    if state.get("sold_out_item_id"):
        return "substitution"
    if not state.get("needs_confirmation") or not cart_as_payload(state).get("items"):
        return "finish"
    return "verifier"


def _route_after_verifier(state: DastarkhwanAgentState) -> str:
    if (state.get("verification") or {}).get("passed"):
        return "finish"
    return "clarify"


def _route_after_clarify(state: DastarkhwanAgentState) -> str:
    return "handoff" if state.get("handoff") else "finish"


def _route_after_confirm(state: DastarkhwanAgentState) -> str:
    return "evaluate" if state.get("order_status") == "placed" and cart_as_payload(state).get("items") else "finish"


def _route_after_evaluate(state: DastarkhwanAgentState) -> str:
    # Prefer the just-computed evaluation; fall back to verification for older checkpoints.
    evaluation = state.get("evaluation") or state.get("verification") or {}
    if evaluation.get("passed") is True and not state.get("handoff"):
        return "save"
    return "handoff"


def build_graph(
    checkpointer: Any,
    db_session_factory: sessionmaker = SessionLocal,
):
    """Build the customer ordering graph with a caller-owned PostgreSQL checkpointer.

    Keep the checkpointer context open for as long as this compiled graph is used.
    Invoke it through ``invoke_graph`` so the session_id is always its thread_id.
    """
    workflow = StateGraph(DastarkhwanAgentState)
    workflow.add_node("capture_user", _adapt_node(_capture_user_turn))
    workflow.add_node("recover", _adapt_node(_recover_session_node))
    workflow.add_node("recovery_verify", _adapt_node(_verify_recovered_cart_node))
    workflow.add_node("router", _using_db(db_session_factory, router_node))
    workflow.add_node("order", _using_db(db_session_factory, order_node))
    workflow.add_node("barge_in", _using_db(db_session_factory, _barge_in_node))
    workflow.add_node("tools", _using_db(db_session_factory, _tools_node))
    workflow.add_node("verifier", _using_db(db_session_factory, _verifier_node))
    workflow.add_node("clarify", _adapt_node(clarify_node))
    workflow.add_node("substitution", _using_db(db_session_factory, _substitution_node))
    workflow.add_node("cancel_cart", _adapt_node(_cancel_cart_node))
    workflow.add_node("confirm", _adapt_node(confirm_node))
    workflow.add_node("evaluate", _using_db(db_session_factory, evaluate_order))
    workflow.add_node("save", _using_db(db_session_factory, _save_order_node))
    workflow.add_node("handoff", _using_db(db_session_factory, _handoff_for_customer_request))
    workflow.add_node("greeting", _adapt_node(_greeting_node))
    workflow.add_node("unsupported", _adapt_node(_unsupported_intent_node))
    workflow.add_node("booking", _using_db(db_session_factory, _booking_node))
    workflow.add_node("analytics", _using_db(db_session_factory, _analytics_query_node))
    workflow.add_node("menu", _using_db(db_session_factory, _menu_node))
    workflow.add_node("cart", _using_db(db_session_factory, _cart_node))
    workflow.add_node("status", _using_db(db_session_factory, _status_node))
    workflow.add_node("finish", _adapt_node(_append_assistant_turn))

    workflow.add_edge(START, "capture_user")
    workflow.add_conditional_edges(
        "capture_user",
        _route_after_capture,
        {"recover": "recover", "recovery_verify": "recovery_verify", "router": "router"},
    )
    workflow.add_edge("recover", "finish")
    workflow.add_conditional_edges(
        "router",
        _route_after_router,
        {
            "order": "order",
            "barge_in": "barge_in",
            "confirm": "confirm",
            "cancel_cart": "cancel_cart",
            "recovery_verify": "recovery_verify",
            "handoff": "handoff",
            "greeting": "greeting",
            "unsupported": "unsupported",
            "booking": "booking",
            "analytics": "analytics",
            "menu": "menu",
            "cart": "cart",
            "status": "status",
            "menu_question": "order",
        },
    )
    workflow.add_edge("order", "tools")
    workflow.add_edge("barge_in", "tools")
    workflow.add_conditional_edges(
        "recovery_verify",
        _route_after_recovery_verification,
        {"barge_in": "barge_in", "router": "router", "finish": "finish", "save": "save"},
    )
    workflow.add_conditional_edges(
        "tools",
        _route_after_tools,
        {"substitution": "substitution", "verifier": "verifier", "handoff": "handoff", "finish": "finish"},
    )
    workflow.add_conditional_edges(
        "verifier",
        _route_after_verifier,
        {"finish": "finish", "clarify": "clarify"},
    )
    workflow.add_conditional_edges(
        "clarify",
        _route_after_clarify,
        {"handoff": "handoff", "finish": "finish"},
    )
    workflow.add_conditional_edges(
        "confirm",
        _route_after_confirm,
        {"evaluate": "evaluate", "finish": "finish"},
    )
    workflow.add_conditional_edges("evaluate", _route_after_evaluate, {"save": "save", "handoff": "handoff"})
    workflow.add_edge("cancel_cart", "finish")
    workflow.add_edge("save", "finish")
    workflow.add_edge("substitution", "finish")
    workflow.add_edge("greeting", "finish")
    workflow.add_edge("unsupported", "finish")
    workflow.add_edge("booking", "finish")
    workflow.add_edge("analytics", "finish")
    workflow.add_edge("menu", "finish")
    workflow.add_edge("cart", "finish")
    workflow.add_edge("status", "finish")
    workflow.add_edge("finish", END)
    workflow.add_edge("handoff", END)

    return workflow.compile(checkpointer=checkpointer)
