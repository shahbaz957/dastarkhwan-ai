"""LangChain tools for the ordering agent — code owns cart math and menu truth."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import MenuItemModel, OrderModel
from app.agent.substitution import substitute_item
from app.services.confirm_order import EMPTY_CART, place_order_from_cart
from app.services.order_edit import cart_lines_from_order_items, update_order_from_cart
from app.services.ordering_tool_services import (
    analytics_answer,
    apply_substitution_to_cart,
    persist_staff_handoff,
    recovery_snapshot,
    resolve_deal_drink_id,
    resolve_deal_main_id,
    resolve_deal_side_id,
    verify_cart_payload,
)
from app.tools.booking import book_table
from app.tools.orders import cancel_order, get_order_status
from app.tools.availability import check_availability
from app.tools.cart import add_to_cart, update_cart
from app.tools.eta import estimate_eta
from app.tools.search_menu import search_menu
from app.tools.totals import calculate_total
from app.tools.validators import validate_phone


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _resolve_slots_for_llm(
    slots: list[dict[str, Any]] | None,
    menu_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]] | None:
    """Expand deal slot item_ids to human-readable names for the LLM."""
    if not slots:
        return None
    out: list[dict[str, Any]] = []
    for slot in slots:
        choices_out: list[dict[str, Any]] = []
        for choice in slot.get("choices") or []:
            item_id = choice.get("item_id")
            ref = menu_map.get(item_id) or {}
            choices_out.append(
                {
                    "item_id": item_id,
                    "name": ref.get("name") or item_id,
                    "price_delta": int(choice.get("price_delta") or 0),
                }
            )
        out.append(
            {
                "slot_id": slot.get("slot_id"),
                "label": slot.get("label"),
                "required": bool(slot.get("required")),
                "choices": choices_out,
            }
        )
    return out


def _menu_item_for_llm(
    item: MenuItemModel | dict[str, Any],
    menu_map: dict[str, dict[str, Any]],
    *,
    include_modifiers: bool = False,
) -> dict[str, Any]:
    """Serialize a menu row for list/search/get_menu_item tool output."""
    if isinstance(item, MenuItemModel):
        row: dict[str, Any] = {
            "id": item.id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "type": item.type or "item",
            "available": item.available,
        }
        slots = item.slots
        modifiers = item.modifiers
    else:
        row = {
            "id": item["id"],
            "name": item["name"],
            "price": item["price"],
            "category": item.get("category"),
            "type": item.get("type") or "item",
            "available": item.get("available", True),
        }
        slots = item.get("slots")
        modifiers = item.get("modifiers")

    resolved = _resolve_slots_for_llm(slots, menu_map)
    if resolved:
        row["slots"] = resolved
    if include_modifiers and modifiers:
        row["modifiers"] = modifiers
    return row


def _menu_dict(db: Session) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in db.query(MenuItemModel).all():
        out[item.id] = {
            "id": item.id,
            "name": item.name,
            "price": item.price,
            "category": item.category,
            "available": item.available,
            "allergens": item.allergens or [],
            "modifiers": item.modifiers or [],
            "type": item.type or "item",
            "aliases": item.aliases or [],
            "slots": item.slots,
            "prep_time_minutes": item.prep_time_minutes,
        }
    return out


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def resolve_menu_item(query: str, db: Session) -> dict[str, Any]:
    """Resolve a spoken/typed dish name to a menu id, or ask for clarification."""
    from app.agent.order_node import normalize_menu_text
    q = _normalize(normalize_menu_text(query))
    if not q:
        return {"ok": False, "error": "Empty item name", "clarify": None}

    # Ambiguous generics — force clarify before guessing.
    if re.search(r"\bbiryani\b|بریانی", q) and not any(
        k in q for k in ("chicken", "beef", "چکن", "بیف", "deal")
    ):
        return {
            "ok": False,
            "clarify": "biryani",
            "message": "Chicken biryani or beef biryani?",
            "options": ["chicken_biryani", "beef_biryani"],
        }
    if re.search(r"\bkarahi\b|\bkarhai\b|کڑاہی", q) and not any(
        k in q for k in ("half", "full", "aadhi", "poori", "آدھی", "پوری", "ہاف", "فل")
    ):
        return {
            "ok": False,
            "clarify": "karahi",
            "message": "Half karahi or full karahi?",
            "options": ["chicken_karahi_half", "chicken_karahi_full"],
        }

    # Prefer exact id / alias hits from search, then scoring.
    hits = search_menu(q, db)
    menu = _menu_dict(db)

    # Direct id
    if q.replace(" ", "_") in menu:
        item = menu[q.replace(" ", "_")]
        return {"ok": True, "item": item}

    # Heuristic expands
    if "chicken biryani" in q or "چکن بریانی" in q:
        item = menu.get("chicken_biryani")
        if item:
            return {"ok": True, "item": item}
    if "beef biryani" in q or "بیف بریانی" in q:
        item = menu.get("beef_biryani")
        if item:
            return {"ok": True, "item": item}
    if ("half" in q or "ہاف" in q or "آدھی" in q) and ("karahi" in q or "کڑاہی" in q) and "mutton" not in q and "مٹن" not in q:
        item = menu.get("chicken_karahi_half")
        if item:
            return {"ok": True, "item": item}
    if ("full" in q or "فل" in q or "پوری" in q) and ("karahi" in q or "کڑاہی" in q) and "mutton" not in q and "مٹن" not in q:
        item = menu.get("chicken_karahi_full")
        if item:
            return {"ok": True, "item": item}

    if len(hits) == 1:
        return {"ok": True, "item": hits[0]}
    if len(hits) > 1:
        # Prefer available exact-ish name
        available = [h for h in hits if h.get("available")]
        pool = available or hits
        if len(pool) == 1:
            return {"ok": True, "item": pool[0]}
        return {
            "ok": False,
            "clarify": "choice",
            "message": "Which one did you mean?",
            "options": [{"id": h["id"], "name": h["name"], "price": h["price"]} for h in pool[:6]],
        }

    # Fallback: substring against all names/aliases
    for item in menu.values():
        terms = [item["id"], item["name"], item["id"].replace("_", " "), *(item.get("aliases") or [])]
        if any(q in _normalize(t) or _normalize(t) in q for t in terms if t):
            return {"ok": True, "item": item}

    return {"ok": False, "error": f"No menu item matched '{query}'", "clarify": None}


def _allergies(state: dict[str, Any]) -> list[str]:
    customer = state.get("customer") or {}
    raw = state.get("allergies") or customer.get("allergies") or []
    return [str(a) for a in raw if a]


def _transcript_from_state(state: dict[str, Any]) -> list[dict[str, Any]]:
    return list(state.get("messages") or [])


@dataclass
class OrderingContext:
    db: Session
    session_id: str
    channel: str = "web"
    state: dict[str, Any] = field(default_factory=dict)
    last_order_id: str | None = None
    last_order_status: str | None = None

    @property
    def cart(self) -> dict[str, Any]:
        return self.state.setdefault("cart", dict(EMPTY_CART))

    @cart.setter
    def cart(self, value: dict[str, Any]) -> None:
        self.state["cart"] = value


class ListMenuArgs(BaseModel):
    category: str | None = Field(None, description="Optional category filter, e.g. mains, drinks, sides")


class SearchMenuArgs(BaseModel):
    query: str = Field(..., description="Dish name or keyword to search")


class GetMenuItemArgs(BaseModel):
    item: str = Field(..., description="Menu item id or natural name, e.g. deal 2, chicken biryani")


class AddItemArgs(BaseModel):
    item: str = Field(..., description="Menu item id or natural name, e.g. chicken biryani")
    qty: int = Field(1, description="Quantity to add", ge=1, le=20)
    spice_level: str | None = Field(None, description="mild, medium, or spicy if applicable")
    person_label: str | None = Field(None, description="Group order label, e.g. Person 1 or Ali")
    main: str | None = Field(None, description="For deals: chicken biryani or beef biryani")
    drink: str | None = Field(None, description="For deals: Pepsi, Coke, or 7Up")
    side: str | None = Field(None, description="Optional deal side: raita or fresh salad")


class UpdateItemArgs(BaseModel):
    item: str = Field(..., description="Cart line item id or name")
    qty: int | None = Field(None, description="New quantity; omit when removing")
    remove: bool = Field(False, description="Set true to remove the line")


class ConfirmOrderArgs(BaseModel):
    confirm: bool = Field(True, description="Must be true to place the order")


class BeginOrderEditArgs(BaseModel):
    order_id: str | None = Field(
        None,
        description="Order id to edit (ord_…). Omit to edit the customer's last placed order.",
    )


class EmptyArgs(BaseModel):
    """No-argument tool schema."""


class CancelOrderArgs(BaseModel):
    order_id: str | None = Field(None, description="Order id to cancel; defaults to last order")


class OrderStatusArgs(BaseModel):
    order_id: str | None = Field(None, description="Order id to check; defaults to last order")


class BookReservationArgs(BaseModel):
    date: str = Field(..., description="e.g. today, tomorrow, kal, 2025-12-14")
    time: str = Field(..., description="e.g. 8 baje, 20:00, raat 8 baje")
    party_size: int = Field(..., ge=1, le=30)
    name: str | None = None
    phone: str | None = None


class StaffHandoffArgs(BaseModel):
    reason: str = Field(
        "customer_request",
        description="customer_request, complaint, evaluation_mismatch, repeated_clarification",
    )
    note: str | None = Field(None, description="Short summary for staff")


class ScheduledPickupArgs(BaseModel):
    scheduled_for: str = Field(
        ...,
        description="ISO-8601 pickup time (e.g. 2025-12-14T19:00:00+05:00) or natural 'tomorrow 7pm'",
    )


class SubstituteItemArgs(BaseModel):
    sold_out_item_id: str = Field(..., description="Menu id that is unavailable")
    substitute_item_id: str | None = Field(
        None, description="Replacement menu id; omit to list ranked alternatives only"
    )


class SetAllergiesArgs(BaseModel):
    allergies: list[str] = Field(default_factory=list, description="e.g. nuts, gluten")


class SetCustomerArgs(BaseModel):
    name: str | None = None
    phone: str | None = Field(None, description="Pakistani mobile e.g. 03001234567")


class AnalyticsQueryArgs(BaseModel):
    question: str = Field(..., description="Natural language analytics question")


class ReportComplaintArgs(BaseModel):
    summary: str = Field(..., description="What went wrong")


class RecoverSessionArgs(BaseModel):
    acknowledge: bool = Field(
        False,
        description="True when customer verified the recovered cart is correct",
    )


def build_ordering_tools(ctx: OrderingContext) -> list[StructuredTool]:
    def list_menu(category: str | None = None) -> str:
        menu_map = _menu_dict(ctx.db)
        items = []
        for item in ctx.db.query(MenuItemModel).filter(MenuItemModel.available == True).all():  # noqa: E712
            if category and category.lower() not in (item.category or "").lower():
                continue
            items.append(_menu_item_for_llm(item, menu_map))
        return _dump({"count": len(items), "items": items})

    def search_menu_tool(query: str) -> str:
        menu_map = _menu_dict(ctx.db)
        hits = search_menu(query, ctx.db)
        return _dump(
            {
                "query": query,
                "items": [_menu_item_for_llm(h, menu_map, include_modifiers=True) for h in hits],
            }
        )

    def get_menu_item(item: str) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        if not resolved.get("ok"):
            return _dump(resolved)
        menu_map = _menu_dict(ctx.db)
        detail = _menu_item_for_llm(resolved["item"], menu_map, include_modifiers=True)
        return _dump({"ok": True, "item": detail})

    def get_cart() -> str:
        cart = calculate_total(ctx.cart, ctx.db)
        ctx.cart = cart
        eta = estimate_eta(cart.get("items") or [], ctx.db) if cart.get("items") else None
        ctx.state["eta_minutes"] = eta
        ctx.state["needs_confirmation"] = bool(cart.get("items"))
        return _dump({"cart": cart, "eta_minutes": eta, "needs_confirmation": bool(cart.get("items"))})

    def add_item(
        item: str,
        qty: int = 1,
        spice_level: str | None = None,
        person_label: str | None = None,
        main: str | None = None,
        drink: str | None = None,
        side: str | None = None,
    ) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        if not resolved.get("ok"):
            return _dump(resolved)
        menu_item = resolved["item"]
        item_id = menu_item["id"]
        avail = check_availability(item_id, ctx.db)
        if not avail.get("available"):
            alts = substitute_item(item_id, ctx.db, allergies=_allergies(ctx.state))
            return _dump(
                {
                    "ok": False,
                    "error": f"{menu_item.get('name', item_id)} is sold out",
                    "alternatives": avail.get("alternatives") or alts,
                    "hint": "Call substitute_item or pick an alternative id.",
                }
            )

        modifiers: dict[str, Any] = {}
        if spice_level:
            modifiers["spice_level"] = spice_level.lower()
        selections: dict[str, Any] = {}
        if menu_item.get("type") == "deal":
            main_id = resolve_deal_main_id(main)
            if not main_id:
                return _dump(
                    {
                        "ok": False,
                        "clarify": "main",
                        "message": "For the deal, choose main: chicken biryani or beef biryani?",
                    }
                )
            drink_id = resolve_deal_drink_id(drink)
            if not drink_id:
                return _dump(
                    {
                        "ok": False,
                        "clarify": "drink",
                        "message": "Which drink for the deal — Pepsi, Coke, or 7Up?",
                    }
                )
            selections["main"] = main_id
            selections["drink"] = drink_id
            side_id = resolve_deal_side_id(side)
            if side_id:
                selections["side"] = side_id

        menu_map = _menu_dict(ctx.db)
        allergies = _allergies(ctx.state)
        new_cart = add_to_cart(
            ctx.cart,
            item_id=item_id,
            name=menu_item.get("name", item_id),
            unit_price=int(menu_item.get("price", 0) or 0),
            qty=qty,
            modifiers=modifiers or None,
            selections=selections or None,
            person_label=person_label,
            menu_items_dict=menu_map,
            allergies=allergies,
        )
        evaluation = new_cart.get("evaluation") or {}
        if evaluation.get("passed") is False:
            return _dump({"ok": False, "error": evaluation.get("errors") or evaluation.get("mismatches"), "cart": ctx.cart})
        ctx.cart = calculate_total(new_cart, ctx.db)
        ctx.state["needs_confirmation"] = True
        ctx.state["eta_minutes"] = estimate_eta(ctx.cart.get("items") or [], ctx.db)
        return _dump({"ok": True, "added": {"item_id": item_id, "qty": qty}, "cart": ctx.cart})

    def update_item(item: str, qty: int | None = None, remove: bool = False) -> str:
        resolved = resolve_menu_item(item, ctx.db)
        item_id = None
        if resolved.get("ok"):
            item_id = resolved["item"]["id"]
        else:
            # try match against cart lines by substring
            q = _normalize(item)
            for line in ctx.cart.get("items") or []:
                if q in _normalize(line.get("name", "")) or q in _normalize(line.get("item_id", "")):
                    item_id = line["item_id"]
                    break
        if not item_id:
            return _dump({"ok": False, "error": f"Could not find '{item}' in menu/cart"})

        menu_map = _menu_dict(ctx.db)
        new_cart = update_cart(
            ctx.cart,
            item_id=item_id,
            qty=qty,
            remove=remove,
            menu_items_dict=menu_map,
            allergies=_allergies(ctx.state),
        )
        evaluation = new_cart.get("evaluation") or {}
        if evaluation.get("passed") is False and (new_cart.get("items") or []):
            return _dump({"ok": False, "error": evaluation.get("errors") or evaluation.get("mismatches"), "cart": ctx.cart})
        ctx.cart = calculate_total(new_cart, ctx.db)
        ctx.state["needs_confirmation"] = bool(ctx.cart.get("items"))
        ctx.state["eta_minutes"] = (
            estimate_eta(ctx.cart.get("items") or [], ctx.db) if ctx.cart.get("items") else None
        )
        return _dump({"ok": True, "cart": ctx.cart})

    def begin_order_edit(order_id: str | None = None) -> str:
        oid = (
            (order_id or "").strip()
            or ctx.state.get("editing_order_id")
            or ctx.state.get("last_order_id")
            or ctx.state.get("order_id")
            or ctx.last_order_id
        )
        if not oid:
            return _dump({"ok": False, "error": "No order id to edit — ask for the order number."})
        order = ctx.db.query(OrderModel).filter(OrderModel.order_id == oid).first()
        if order is None or order.session_id != ctx.session_id:
            return _dump({"ok": False, "error": "Order not found for this session", "order_id": oid})
        detail, status_code = get_order_status(oid, ctx.db)
        if status_code != 200:
            return _dump({"ok": False, "error": detail.get("error", "Order not found"), "order_id": oid})
        if not detail.get("can_change"):
            return _dump(
                {
                    "ok": False,
                    "error": f"Order {oid} cannot be changed (status {detail.get('status')}).",
                    "order_id": oid,
                }
            )
        cart = calculate_total(
            {
                "items": cart_lines_from_order_items(detail.get("items") or []),
                "subtotal": 0,
                "tax": 0,
                "total": 0,
            },
            ctx.db,
        )
        ctx.cart = cart
        ctx.state["editing_order_id"] = oid
        ctx.state["last_order_id"] = oid
        ctx.state["order_id"] = oid
        ctx.state["order_status"] = detail.get("status")
        ctx.state["needs_confirmation"] = True
        ctx.state["eta_minutes"] = estimate_eta(cart.get("items") or [], ctx.db)
        ctx.last_order_id = oid
        ctx.last_order_status = detail.get("status")
        return _dump(
            {
                "ok": True,
                "editing_order_id": oid,
                "cart": cart,
                "message": "Cart loaded from existing order — change items, then confirm to update the same order id.",
            }
        )

    def confirm_order(confirm: bool = True) -> str:
        if not confirm:
            return _dump({"ok": False, "error": "Confirmation cancelled"})
        editing_id = ctx.state.get("editing_order_id")
        if editing_id:
            result = update_order_from_cart(
                ctx.db,
                order_id=editing_id,
                cart=ctx.cart,
                channel=ctx.channel,
                session_id=ctx.session_id,
            )
        else:
            result = place_order_from_cart(
                ctx.db,
                cart=ctx.cart,
                channel=ctx.channel,
                customer=ctx.state.get("customer"),
                scheduled_for=ctx.state.get("scheduled_for"),
                order_type="pickup" if ctx.state.get("scheduled_for") else "takeaway",
                session_id=ctx.session_id,
            )
        if not result.get("ok"):
            return _dump(result)
        oid = result["order_id"]
        ctx.last_order_id = oid
        ctx.last_order_status = result["order_status"]
        ctx.state["last_order_id"] = oid
        ctx.state["order_id"] = oid
        ctx.state["order_status"] = result["order_status"]
        ctx.state["eta_minutes"] = result.get("eta_minutes")
        ctx.state["needs_confirmation"] = False
        ctx.state.pop("editing_order_id", None)
        ctx.cart = dict(EMPTY_CART)
        ctx.state.pop("scheduled_for", None)
        result = {**result, "updated": bool(editing_id)}
        return _dump(result)

    def cancel_order_tool(order_id: str | None = None) -> str:
        oid = (
            (order_id or "").strip()
            or ctx.state.get("order_id")
            or ctx.state.get("last_order_id")
            or ctx.last_order_id
        )
        if not oid:
            return _dump({"ok": False, "error": "No order id to cancel"})
        order = ctx.db.query(OrderModel).filter(OrderModel.order_id == oid).first()
        if order is None or order.session_id != ctx.session_id:
            return _dump({"ok": False, "error": "Order not found for this session", "order_id": oid})
        payload, code = cancel_order(oid, ctx.db, session_id=ctx.session_id)
        if code != 200:
            return _dump({"ok": False, **payload})
        if ctx.state.get("editing_order_id") == oid:
            ctx.state.pop("editing_order_id", None)
        ctx.last_order_id = oid
        ctx.last_order_status = "cancelled"
        ctx.state["last_order_id"] = oid
        ctx.state["order_id"] = oid
        ctx.state["order_status"] = "cancelled"
        ctx.state["eta_minutes"] = None
        ctx.cart = dict(EMPTY_CART)
        ctx.state["needs_confirmation"] = False
        return _dump({"ok": True, **payload})

    def get_order_status_tool(order_id: str | None = None) -> str:
        oid = (
            (order_id or "").strip()
            or ctx.state.get("order_id")
            or ctx.state.get("last_order_id")
            or ctx.last_order_id
        )
        if not oid:
            return _dump({"ok": False, "error": "No order id — ask the customer for their order number."})
        order = ctx.db.query(OrderModel).filter(OrderModel.order_id == oid).first()
        if order is None or order.session_id != ctx.session_id:
            return _dump({"ok": False, "error": "Order not found for this session", "order_id": oid})
        payload, code = get_order_status(oid, ctx.db, session_id=ctx.session_id)
        return _dump({"ok": code == 200, **payload})

    def book_reservation(
        date: str,
        time: str,
        party_size: int,
        name: str | None = None,
        phone: str | None = None,
    ) -> str:
        customer = dict(ctx.state.get("customer") or {})
        use_name = (name or customer.get("name") or "").strip()
        use_phone = (phone or customer.get("phone") or "").strip()
        if not use_name or not validate_phone(use_phone):
            return _dump(
                {
                    "ok": False,
                    "error": "Need customer name and valid Pakistani mobile — use set_customer first.",
                }
            )
        result = book_table(use_name, use_phone, date, time, party_size, ctx.db)
        return _dump({"ok": True, **result})

    def request_staff_handoff(reason: str = "customer_request", note: str | None = None) -> str:
        cart = calculate_total(ctx.cart, ctx.db)
        transcript = _transcript_from_state(ctx.state)
        if note:
            transcript = [*transcript, {"role": "system", "content": note}]
        out = persist_staff_handoff(
            ctx.db,
            session_id=ctx.session_id,
            reason=reason,
            transcript=transcript,
            cart=cart,
        )
        ctx.state["handoff"] = True
        ctx.state["handoff_reason"] = reason
        ctx.state["handoff_id"] = out["handoff_id"]
        return _dump(out)

    def set_scheduled_pickup(scheduled_for: str) -> str:
        value = scheduled_for.strip()
        if not value:
            return _dump({"ok": False, "error": "scheduled_for is required"})
        ctx.state["scheduled_for"] = value
        return _dump({"ok": True, "scheduled_for": value})

    def substitute_sold_out_item(
        sold_out_item_id: str,
        substitute_item_id: str | None = None,
    ) -> str:
        menu_map = _menu_dict(ctx.db)
        if not substitute_item_id:
            options = substitute_item(sold_out_item_id, ctx.db, allergies=_allergies(ctx.state))
            return _dump({"ok": True, "alternatives": options})
        result = apply_substitution_to_cart(
            ctx.cart,
            sold_out_item_id=sold_out_item_id,
            substitute_item_id=substitute_item_id,
            menu_items_dict=menu_map,
            db=ctx.db,
            allergies=_allergies(ctx.state),
        )
        if not result.get("ok"):
            return _dump(result)
        ctx.cart = calculate_total(result["cart"], ctx.db)
        ctx.state["needs_confirmation"] = True
        return _dump(result)

    def recover_session_cart(acknowledge: bool = False) -> str:
        snap = recovery_snapshot(ctx.cart)
        if not snap.get("ok"):
            return _dump(snap)
        if acknowledge:
            ctx.state["recovery_verification_pending"] = False
            ctx.state["recovered_session"] = False
            return _dump({"ok": True, "verified": True, "cart": ctx.cart})
        ctx.state["recovery_verification_pending"] = True
        ctx.state["recovered_session"] = True
        ctx.state["needs_confirmation"] = True
        return _dump(
            {
                "ok": True,
                "recovered_session": True,
                "recovery_verification_pending": True,
                "summary": snap["summary"],
                "total": snap["total"],
                "message": "Ask customer to verify recovered cart or say what to change.",
            }
        )

    def verify_cart() -> str:
        menu_map = _menu_dict(ctx.db)
        cart = calculate_total(ctx.cart, ctx.db)
        evaluation = verify_cart_payload(cart, menu_map, _allergies(ctx.state))
        ctx.cart = cart
        ctx.cart["evaluation"] = evaluation
        if not evaluation.get("passed"):
            ctx.state["handoff"] = True
            ctx.state["handoff_reason"] = "evaluation_mismatch"
        return _dump({"ok": evaluation.get("passed", False), "evaluation": evaluation, "cart": cart})

    def set_customer_allergies(allergies: list[str]) -> str:
        ctx.state["allergies"] = [a.strip() for a in allergies if a and str(a).strip()]
        customer = dict(ctx.state.get("customer") or {})
        customer["allergies"] = ctx.state["allergies"]
        ctx.state["customer"] = customer
        return _dump({"ok": True, "allergies": ctx.state["allergies"]})

    def set_customer(name: str | None = None, phone: str | None = None) -> str:
        customer = dict(ctx.state.get("customer") or {"name": None, "phone": None})
        if name:
            customer["name"] = name.strip()
        if phone:
            if not validate_phone(phone):
                return _dump({"ok": False, "error": "Invalid Pakistani mobile number"})
            customer["phone"] = phone.strip()
        ctx.state["customer"] = customer
        return _dump({"ok": True, "customer": customer})

    def query_store_analytics(question: str) -> str:
        return _dump(analytics_answer(question, ctx.db))

    def report_complaint(summary: str) -> str:
        return request_staff_handoff(reason="complaint", note=summary)

    tools = [
        StructuredTool.from_function(
            func=list_menu,
            name="list_menu",
            description=(
                "List available menu items with prices. Deals include slots with choice names. "
                "Call when the customer asks what is on the menu."
            ),
            args_schema=ListMenuArgs,
        ),
        StructuredTool.from_function(
            func=search_menu_tool,
            name="search_menu",
            description=(
                "Search the menu for a dish keyword. Deals include a slots array "
                "(choices with names and optional price_delta)."
            ),
            args_schema=SearchMenuArgs,
        ),
        StructuredTool.from_function(
            func=get_menu_item,
            name="get_menu_item",
            description=(
                "Full details for one menu item by id or spoken name. "
                "Use for deal composition, modifiers, and prices."
            ),
            args_schema=GetMenuItemArgs,
        ),
        StructuredTool.from_function(
            func=lambda: get_cart(),
            name="get_cart",
            description="Show the current cart, totals, and ETA.",
            args_schema=EmptyArgs,
        ),
        StructuredTool.from_function(
            func=add_item,
            name="add_item",
            description="Add a menu item to the cart. Use exact variants (chicken/beef, half/full).",
            args_schema=AddItemArgs,
        ),
        StructuredTool.from_function(
            func=update_item,
            name="update_item",
            description="Change quantity or remove an item from the cart.",
            args_schema=UpdateItemArgs,
        ),
        StructuredTool.from_function(
            func=begin_order_edit,
            name="begin_order_edit",
            description=(
                "Load an existing placed order into the cart for changes. "
                "Always call this before cart edits when the customer wants to change a prior order. "
                "confirm_order then updates the same order id (no new order)."
            ),
            args_schema=BeginOrderEditArgs,
        ),
        StructuredTool.from_function(
            func=confirm_order,
            name="confirm_order",
            description=(
                "Place or update the order after the customer clearly confirms. "
                "If begin_order_edit was used, this updates the same order id."
            ),
            args_schema=ConfirmOrderArgs,
        ),
        StructuredTool.from_function(
            func=cancel_order_tool,
            name="cancel_order",
            description="Cancel a placed order (placed/accepted/scheduled).",
            args_schema=CancelOrderArgs,
        ),
        StructuredTool.from_function(
            func=get_order_status_tool,
            name="get_order_status",
            description="Check status, items, and total for an order.",
            args_schema=OrderStatusArgs,
        ),
        StructuredTool.from_function(
            func=book_reservation,
            name="book_reservation",
            description="Book a dining table (needs set_customer name + phone).",
            args_schema=BookReservationArgs,
        ),
        StructuredTool.from_function(
            func=request_staff_handoff,
            name="request_staff_handoff",
            description="Escalate to human staff with cart + transcript.",
            args_schema=StaffHandoffArgs,
        ),
        StructuredTool.from_function(
            func=set_scheduled_pickup,
            name="set_scheduled_pickup",
            description="Set future pickup ISO time before confirm_order.",
            args_schema=ScheduledPickupArgs,
        ),
        StructuredTool.from_function(
            func=substitute_sold_out_item,
            name="substitute_item",
            description="List or apply allergy-safe substitutes for a sold-out item.",
            args_schema=SubstituteItemArgs,
        ),
        StructuredTool.from_function(
            func=recover_session_cart,
            name="recover_session_cart",
            description="Surface persisted cart after reconnect; acknowledge when verified.",
            args_schema=RecoverSessionArgs,
        ),
        StructuredTool.from_function(
            func=verify_cart,
            name="verify_cart",
            description="Validate cart slots, limits, and customer allergies.",
            args_schema=EmptyArgs,
        ),
        StructuredTool.from_function(
            func=set_customer_allergies,
            name="set_allergies",
            description="Store customer allergy list for cart validation.",
            args_schema=SetAllergiesArgs,
        ),
        StructuredTool.from_function(
            func=set_customer,
            name="set_customer",
            description="Store customer name/phone for reservations.",
            args_schema=SetCustomerArgs,
        ),
        StructuredTool.from_function(
            func=query_store_analytics,
            name="query_analytics",
            description="Answer simple store analytics questions (top dishes, peak hour, etc.).",
            args_schema=AnalyticsQueryArgs,
        ),
        StructuredTool.from_function(
            func=report_complaint,
            name="report_complaint",
            description="Log a complaint and connect to staff.",
            args_schema=ReportComplaintArgs,
        ),
    ]
    return tools


def tool_map(tools: list[StructuredTool]) -> dict[str, Callable[..., str]]:
    return {t.name: t for t in tools}
